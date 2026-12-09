"""Subsample a simulation built from a dataset.

``Simulation.subsample`` keeps a weighted random sample of households and
gives the sample weights with the same totals as before. policyengine-core's
``subsample`` cannot do this for a UK simulation:

- it rebuilds through ``Simulation.build_from_dataset()`` with no arguments,
  and the UK builder takes the dataset to load;
- given that dataset, the UK builder still cannot load what core rebuilds
  from: core's flat-file ``Dataset``, which ``Dataset.load_dataset`` does not
  read. The UK builder would also rebuild every year from the first one,
  projected forward, rather than keep each year's inputs;
- it reads each person's household and benefit unit back from the stored
  ``person_household_id`` and ``person_benunit_id`` inputs, which need not
  match the populations: ``set_input`` can store any value there, and the
  model stores them as 32-bit integers, which change identifiers outside
  that range;
- it rebuilds a ``baseline`` branch, while a UK simulation's baseline is a
  simulation of its own.

So the functions here take the households, benefit units and people from the
simulation's populations, whose identifiers and memberships are exact, and
subsample the baseline and the dataset with the same draw.
"""

import copy
import hashlib
import operator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from policyengine_core.periods import Period, period as period_
from policyengine_core.tracers import SimpleTracer

try:
    # How ``get_branch`` makes a clone that shares the cached arrays instead
    # of copying them (policyengine-core 3.32.27 and later). See
    # ``_copy_sharing_arrays``.
    from policyengine_core.simulations.simulation import (
        _BranchClone,
        _branch_clone,
    )
except ImportError:  # pragma: no cover - a core without shared clones
    _BranchClone = _branch_clone = None

from policyengine_uk.data.dataset_schema import (
    UKMultiYearDataset,
    UKSingleYearDataset,
)
from policyengine_uk.utils.supplied_inputs import (
    is_model_value,
    set_model_value,
    supplied_input_arrays,
)

if TYPE_CHECKING:
    from policyengine_uk.simulation import Simulation

# Variables that count how many units of the population a record stands for.
# A subsample rescales each one that is supplied as an input, so that its
# total over its own entity is unchanged. Each is rescaled on its own, so a
# person weight supplied alongside household weights need not equal the new
# weight of the person's household, as the model's person_weight formula
# makes it; the datasets supply neither person_weight nor benunit_weight.
WEIGHT_VARIABLES = frozenset(
    {
        "household_weight",
        "benunit_weight",
        "person_weight",
        "original_weight",
        "raw_person_weight",
    }
)

# policyengine-core seeds a subsample with the dataset's name by default. UK
# datasets have no name, so every UK subsample without a seed uses this one.
DEFAULT_SEED = "policyengine-uk"

UKDataset = Union[UKSingleYearDataset, UKMultiYearDataset]

# What a simulation records about the data it was built from, which a rebuild
# of its populations resets and a subsample keeps. Each is about variables,
# periods or the dataset as a whole, not about records, so it holds for the
# sample:
# - where each capital gains input came from, by variable and period, and the
#   periods a neutralised capital gains input read as its default;
# - the dataset's ISA income contract for each year, which sets how savings
#   interest is represented and projected;
# - the series the dataset's savings income grows by.
DATASET_RECORDS = (
    "_cgt_input_provenance",
    "_cgt_defaulted_periods",
    "_isa_income_contracts",
    "_savings_income_projection",
)


def _random_state(seed) -> np.random.RandomState:
    """A generator for ``seed``, which may be a number or text.

    NumPy's compatibility guarantee keeps ``RandomState``'s results for a
    fixed seed and calls the same, up to roundoff, so a seed chooses the same
    households wherever it runs. The digest gives the same number in every
    process, which the built-in ``hash`` does not.
    """
    digest = hashlib.sha256(str(seed).encode("utf-8")).digest()
    return np.random.RandomState(int.from_bytes(digest[:4], "big"))


def draw_household_counts(
    weights: np.ndarray, n: int, seed, quantize_weights: bool = True
) -> np.ndarray:
    """Draw ``n`` households with replacement and count each one's draws.

    Only households with a positive weight can be drawn. Each draw picks a
    household with probability proportional to its weight, or with equal
    probability when ``quantize_weights`` is false.

    Returns:
        The number of times each household was drawn; the counts sum to ``n``.
    """
    n = operator.index(n)
    if n < 1:
        raise ValueError(f"A subsample needs at least one household, not {n}.")
    weights = np.asarray(weights, dtype=float)
    if (weights < 0).any():
        raise ValueError("Household weights must not be negative to sample by them.")
    eligible = np.flatnonzero(weights > 0)
    if eligible.size == 0:
        raise ValueError("No household has a positive weight to sample by.")
    if not np.isfinite(weights[eligible]).all():
        raise ValueError("Household weights must be finite to sample by them.")
    probabilities = (
        weights[eligible] / weights[eligible].sum() if quantize_weights else None
    )
    draws = _random_state(seed).choice(
        eligible.size, size=n, replace=True, p=probabilities
    )
    counts = np.zeros(weights.size, dtype=np.int64)
    counts[eligible] = np.bincount(draws, minlength=eligible.size)
    return counts


def rescale_weights(
    weights: np.ndarray, counts: np.ndarray, quantize_weights: bool = True
) -> np.ndarray:
    """Weights for the drawn records that keep the total of ``weights``.

    A drawn record's new weight is proportional to the number of times its
    household was drawn (``counts``), and also to its old weight when
    ``quantize_weights`` is false. A record that was not drawn gets zero, and
    so does a record whose weight is zero: it stands for no one, which a
    subsample keeps. (A household drawn by its weight in one year can have a
    zero weight in another, and a person or benefit unit weight can be zero.)
    """
    weights = np.asarray(weights, dtype=float)
    total = weights.sum()
    if not np.isfinite(total):
        raise ValueError("the weights do not have a finite total")
    if (weights < 0).any():
        raise ValueError("the weights include negative values")
    if total == 0:
        return np.zeros_like(weights)
    drawn = (
        (counts * (weights > 0)).astype(float) if quantize_weights else weights * counts
    )
    drawn_total = drawn.sum()
    if drawn_total == 0:
        raise ValueError(
            "the sampled records have no weight. Draw a different sample, or "
            "sample by this period's weights"
        )
    return drawn * (total / drawn_total)


def _rescaled(name: str, period, weights, counts, quantize_weights) -> np.ndarray:
    try:
        return rescale_weights(weights, counts, quantize_weights)
    except ValueError as error:
        raise ValueError(
            f"Cannot preserve the total of {name} for {period}: {error}."
        ) from error


def _subsample_table(
    table: pd.DataFrame, counts: np.ndarray, period, quantize_weights: bool
) -> pd.DataFrame:
    """The rows of ``table`` drawn at least once, with their new weights."""
    kept = counts > 0
    subsample = table.loc[kept].reset_index(drop=True)
    for column in table.columns:
        if column in WEIGHT_VARIABLES:
            weights = _rescaled(
                column, period, table[column].values, counts, quantize_weights
            )
            subsample[column] = weights[kept]
    return subsample


def _subsample_single_year_dataset(
    dataset: UKSingleYearDataset,
    household_ids: np.ndarray,
    counts: np.ndarray,
    quantize_weights: bool,
    *,
    _population_counts: Optional[Dict[str, Tuple[np.ndarray, np.ndarray]]] = None,
) -> UKSingleYearDataset:
    # Read the stored tables, in which enum columns stay encoded; the public
    # properties decode every enum column of the whole table.
    person, benunit, household = dataset.tables
    from policyengine_uk.data.id_matching import _match_id_positions

    counts_arr = np.asarray(counts)

    def draws_of(households, *, many_to_one: bool = True) -> np.ndarray:
        arr = np.asarray(households)
        if len(arr) == 0:
            return np.zeros(0, dtype=counts_arr.dtype)
        pos = _match_id_positions(household_ids, arr, many_to_one=many_to_one)
        out = np.zeros(len(arr), dtype=counts_arr.dtype)
        valid = pos >= 0
        out[valid] = counts_arr[pos[valid]]
        return out

    # Match this year's full household table against the simulation's household
    # IDs as a 1-to-1 bijection so distinct rows like ["1", b"1"] never collapse.
    year_hh_ids = household["household_id"].to_numpy()
    hh_counts = draws_of(year_hh_ids, many_to_one=False)

    def year_draws_of(households) -> np.ndarray:
        arr = np.asarray(households)
        if len(arr) == 0:
            return np.zeros(0, dtype=counts_arr.dtype)
        pos = _match_id_positions(year_hh_ids, arr, many_to_one=True)
        out = np.zeros(len(arr), dtype=counts_arr.dtype)
        valid = pos >= 0
        out[valid] = hh_counts[pos[valid]]
        if not valid.all():
            out[~valid] = draws_of(arr[~valid], many_to_one=True)
        return out

    def _entity_counts_from_pop(
        entity_key: str, table_ids: np.ndarray, fallback_counts: np.ndarray
    ) -> np.ndarray:
        if (
            _population_counts
            and entity_key in _population_counts
            and len(table_ids) > 0
        ):
            pop_ids, pop_cnts = _population_counts[entity_key]
            pos = _match_id_positions(pop_ids, table_ids, many_to_one=False)
            if (pos >= 0).all():
                return np.asarray(pop_cnts)[pos]
            out = fallback_counts.copy()
            valid = pos >= 0
            out[valid] = np.asarray(pop_cnts)[pos[valid]]
            return out
        return fallback_counts

    # A benefit unit belongs to the household of its members.
    p_bu_pos = _match_id_positions(
        benunit["benunit_id"].to_numpy(),
        person["person_benunit_id"].to_numpy(),
        many_to_one=True,
    )
    bu_hh_list = [None] * len(benunit)
    p_hh_vals = person["person_household_id"].to_numpy().tolist()
    for p_i, bu_i in enumerate(p_bu_pos.tolist()):
        if bu_i >= 0 and bu_hh_list[bu_i] is None:
            bu_hh_list[bu_i] = p_hh_vals[p_i]
    bu_hh = np.array(bu_hh_list, dtype=object)
    person_counts = _entity_counts_from_pop(
        "person",
        person["person_id"].to_numpy()
        if "person_id" in person.columns
        else np.array([], dtype=object),
        year_draws_of(person["person_household_id"]),
    )
    bu_counts = _entity_counts_from_pop(
        "benunit",
        benunit["benunit_id"].to_numpy()
        if "benunit_id" in benunit.columns
        else np.array([], dtype=object),
        year_draws_of(bu_hh),
    )
    tables = [
        _subsample_table(table, table_counts, dataset.time_period, quantize_weights)
        for table, table_counts in (
            (person, person_counts),
            (
                benunit,
                bu_counts,
            ),
            (household, hh_counts),
        )
    ]
    # The year's declarations of how its amounts were measured and grow
    # describe every row, so they hold for the sample.
    subsample = UKSingleYearDataset(
        person=tables[0],
        benunit=tables[1],
        household=tables[2],
        fiscal_year=dataset.time_period,
        energy_price_basis=dataset.energy_price_basis,
        isa_income_contract=copy.deepcopy(dataset.isa_income_contract),
        savings_income_projection=dataset.savings_income_projection,
    )
    subsample._enum_columns = dict(dataset._enum_columns)
    person_kept = person_counts > 0
    sub_pids = (
        tables[0]["person_id"].to_numpy().copy()
        if "person_id" in tables[0].columns
        else None
    )
    from policyengine_uk.data.isa_income import (
        _inherited_isa_for,
        _inherited_non_cash_isa_detail_for,
    )

    inh_isa = _inherited_isa_for(dataset)
    if inh_isa is not None and len(inh_isa) == len(person_kept):
        subsample._inherited_isa = np.asarray(inh_isa, dtype=float)[person_kept].copy()
        subsample._inherited_isa_person_ids = sub_pids
        if getattr(dataset, "_inherited_isa_source", None) is not None:
            subsample._inherited_isa_source = dataset._inherited_isa_source
    inh_det = _inherited_non_cash_isa_detail_for(dataset)
    if inh_det is not None and len(inh_det) == len(person_kept):
        subsample._inherited_non_cash_isa_detail = np.asarray(inh_det, dtype=float)[
            person_kept
        ].copy()
        subsample._inherited_non_cash_isa_detail_person_ids = sub_pids
    return subsample


def subsample_dataset(
    dataset: UKDataset,
    household_ids: np.ndarray,
    counts: np.ndarray,
    quantize_weights: bool = True,
    *,
    _population_counts: Optional[Dict[str, Tuple[np.ndarray, np.ndarray]]] = None,
) -> UKDataset:
    """A copy of ``dataset`` holding the drawn households, for every year.

    Args:
        dataset: The dataset to subsample. It is not changed.
        household_ids: The identifier of each household that could be drawn.
        counts: The number of times each of those households was drawn.
        quantize_weights: As for ``Simulation.subsample``.
    """
    if isinstance(dataset, UKMultiYearDataset):
        subsample = UKMultiYearDataset(
            datasets=[
                _subsample_single_year_dataset(
                    dataset[year],
                    household_ids,
                    counts,
                    quantize_weights,
                    _population_counts=_population_counts,
                )
                for year in dataset.years
            ]
        )
        # Which capital gains inputs the loader projected, by variable and
        # year, which a simulation built from the dataset reports.
        if hasattr(dataset, "_cgt_extension_provenance"):
            subsample._cgt_extension_provenance = copy.deepcopy(
                dataset._cgt_extension_provenance
            )
        return subsample
    return _subsample_single_year_dataset(
        dataset,
        household_ids,
        counts,
        quantize_weights,
        _population_counts=_population_counts,
    )


@dataclass
class _Subsample:
    """What one simulation holds once it is subsampled."""

    simulation: "Simulation"
    # The arguments of Simulation.build_from_ids.
    ids: Tuple[np.ndarray, ...]
    # Each supplied input, cut down to the sample, and whether it is the
    # model's own value (set_model_value) rather than a supplied one.
    inputs: List[Tuple[str, Period, np.ndarray, bool]]
    dataset: Optional[UKDataset]
    # The values of DATASET_RECORDS the simulation holds.
    records: Dict[str, object]


def _sorted_positions(kept: np.ndarray, ids: np.ndarray) -> np.ndarray:
    """Positions of the kept members of a group population, ordered by
    identifier, which is the order ``Simulation.build_from_ids`` gives them."""
    positions = np.flatnonzero(kept)
    return positions[np.argsort(ids[positions], kind="stable")]


def _plan(
    simulation: "Simulation",
    household_ids: np.ndarray,
    counts: np.ndarray,
    quantize_weights: bool,
    datasets: Dict[int, UKDataset],
) -> _Subsample:
    """Work out the subsample of ``simulation`` without changing it."""
    person = simulation.populations["person"]
    benunit = simulation.populations["benunit"]
    household = simulation.populations["household"]
    if not np.array_equal(np.asarray(household.ids), household_ids):
        raise ValueError(
            "A simulation and its baseline must hold the same households to "
            "be subsampled together."
        )
    person_household = np.asarray(household.members_entity_id)
    person_benunit = np.asarray(benunit.members_entity_id)

    # A benefit unit is kept with its household, so it must sit within one.
    benunit_household = np.full(benunit.count, -1)
    benunit_household[person_benunit] = person_household
    if not np.array_equal(benunit_household[person_benunit], person_household):
        raise ValueError(
            "Cannot subsample: a benefit unit has members in more than one household."
        )
    members = np.bincount(person_household, minlength=household.count)
    if (members[counts > 0] == 0).any():
        raise ValueError("Cannot subsample: a sampled household has no members.")

    entity_counts = {
        "person": counts[person_household],
        "benunit": np.where(benunit_household >= 0, counts[benunit_household], 0),
        "household": counts,
    }
    positions = {
        "person": np.flatnonzero(entity_counts["person"] > 0),
        "benunit": _sorted_positions(
            entity_counts["benunit"] > 0, np.asarray(benunit.ids)
        ),
        "household": _sorted_positions(counts > 0, household_ids),
    }

    inputs = []
    for name, period, values in supplied_input_arrays(simulation):
        entity_key = simulation.tax_benefit_system.get_variable(name).entity.key
        model = is_model_value(simulation, name, period, values)
        if name in WEIGHT_VARIABLES:
            values = _rescaled(
                name, period, values, entity_counts[entity_key], quantize_weights
            )
        inputs.append((name, period, values[positions[entity_key]], model))

    # A simulation and its baseline usually share one dataset object, so
    # subsample each dataset once and share the result in the same way.
    dataset = simulation.dataset
    if dataset is not None:
        if id(dataset) not in datasets:
            datasets[id(dataset)] = subsample_dataset(
                dataset,
                household_ids,
                counts,
                quantize_weights,
                _population_counts={
                    "person": (np.asarray(person.ids), entity_counts["person"]),
                    "benunit": (np.asarray(benunit.ids), entity_counts["benunit"]),
                },
            )
        dataset = datasets[id(dataset)]

    kept_people = positions["person"]
    records = {
        name: copy.deepcopy(getattr(simulation, name))
        for name in DATASET_RECORDS
        if hasattr(simulation, name)
    }
    hh_pos = positions["household"].tolist()
    for slot_attr in (
        "_inferred_geo_slots",
        "_inferred_brma_slots",
        "_geo_barrier_slots",
        "_explicit_move_slots",
        "_blank_oa_with_geo_slots",
    ):
        slot_map = getattr(simulation, slot_attr, None)
        if slot_map:
            records[slot_attr] = {
                y: {new_i for new_i, old_i in enumerate(hh_pos) if old_i in old_idxs}
                for y, old_idxs in slot_map.items()
            }
    dc_map = getattr(simulation, "_dataset_year_geo_constraints", None)
    if dc_map:
        records["_dataset_year_geo_constraints"] = {
            y: {
                new_i: copy.deepcopy(old_row_map[old_i])
                for new_i, old_i in enumerate(hh_pos)
                if old_i in old_row_map
            }
            for y, old_row_map in dc_map.items()
        }
    return _Subsample(
        simulation=simulation,
        ids=(
            np.asarray(person.ids)[kept_people],
            np.asarray(benunit.ids)[person_benunit[kept_people]],
            household_ids[person_household[kept_people]],
            np.asarray(benunit.ids)[positions["benunit"]],
            household_ids[positions["household"]],
        ),
        inputs=inputs,
        dataset=dataset,
        records=records,
    )


def _apply(
    subsample: _Subsample, simulation: "Simulation", tracer: SimpleTracer
) -> None:
    """Rebuild ``simulation`` on ``subsample``, which was worked out for it
    or for the simulation it is a copy of."""
    start_instant = simulation.start_instant
    # Branches hold the populations the subsample replaces; formulas make
    # them again when they next ask for them.
    simulation.branches = {}
    # The rebuild replaces every stored value, so the record of inputs, and
    # of what was calculated from them, starts again with the inputs it sets.
    simulation._user_input_keys = set()
    simulation._store_history = None
    # A trace of calculations on the replaced populations would otherwise be
    # reported for the sample: a flat trace keeps a variable's first value.
    simulation.tracer = tracer
    simulation.build_from_ids(*subsample.ids)
    prev_loading = getattr(simulation, "_loading_dataset", False)
    simulation._loading_dataset = True
    try:
        for name, period, values, model in subsample.inputs:
            holder = simulation.get_holder(name)
            if holder.variable.is_neutralized:
                # These are canonical stored inputs, not new inputs. set_input
                # rejects them while neutralised, but they must survive so the
                # input record and a later restoration still see them.
                holder._set(period, values, simulation.branch_name, is_input=True)
                if model:
                    simulation._model_values[(name, simulation.branch_name, period)] = (
                        np.array(values)
                    )
            elif model:
                # Keep it the model's: formulas that ask whether a value was
                # supplied would otherwise read it as the user's.
                set_model_value(simulation, name, period, values)
            else:
                simulation.set_input(name, period, values)
    finally:
        simulation._loading_dataset = prev_loading
    # The rebuild reset what the simulation recorded about its data, and
    # recorded each capital gains input as supplied; restore them.
    for name, value in subsample.records.items():
        setattr(simulation, name, copy.deepcopy(value))
    simulation.start_instant = start_instant
    # Drop results calculated on the populations the subsample replaced.
    simulation._invalidate_all_caches()
    simulation.dataset = subsample.dataset


def _copy_sharing_arrays(simulation: "Simulation") -> "Simulation":
    """A clone of ``simulation`` that shares its cached arrays.

    ``clone`` copies every cached array, and the subsample discards them all
    at once, so for a full-size baseline that doubles its memory for nothing.
    Announce the clone as ``get_branch`` does: the copy then reads views of
    the arrays and copies one only if it reads it, which it never does. The
    simulation is not changed; with a core that cannot share, the arrays are
    copied.
    """
    if _branch_clone is None:  # pragma: no cover - a core without shared clones
        return simulation.clone(debug=simulation.debug, trace=simulation.trace)
    request = _BranchClone(simulation)
    token = _branch_clone.set(request)
    try:
        return simulation.clone(debug=simulation.debug, trace=simulation.trace)
    finally:
        request.pending = False
        _branch_clone.reset(token)


def _sampling_weights(simulation: "Simulation", time_period) -> np.ndarray:
    """Household weights for ``time_period``, to draw the sample by.

    A period before the first supplied weights has none: the model would
    return the default weight of one for every household. Use the first
    supplied weights for such a period.
    """
    periods = sorted(
        (
            period
            for name, period, _ in supplied_input_arrays(simulation)
            if name == "household_weight"
        ),
        key=lambda period: period.start,
    )
    if not periods:
        raise ValueError(
            "Cannot subsample a simulation that was given no household_weight values."
        )
    requested = period_(time_period)
    if requested.start < periods[0].start:
        requested = periods[0]
    return np.asarray(simulation.calculate("household_weight", requested))


def subsample_simulation(
    simulation: "Simulation",
    n: Optional[int] = None,
    frac: Optional[float] = None,
    seed=None,
    time_period=None,
    quantize_weights: bool = True,
) -> "Simulation":
    """Subsample ``simulation`` in place; see ``Simulation.subsample``."""
    if not simulation.built_from_dataset:
        raise ValueError("Only a simulation built from a dataset can be subsampled.")
    if simulation.branch_name != "default":
        raise ValueError("Subsample a simulation, not one of its branches.")
    if n is None and frac is None:
        raise ValueError("Either n or frac must be provided.")
    if time_period is None:
        time_period = simulation.default_calculation_period

    weights = _sampling_weights(simulation, time_period)
    if n is None:
        n = int(len(weights) * frac)
    counts = draw_household_counts(
        weights, n, DEFAULT_SEED if seed is None else seed, quantize_weights
    )

    # The baseline is a simulation of its own, with a baseline of its own
    # when this one has a scenario. Give each of them the same households.
    simulations = []
    while simulation is not None and simulation not in simulations:
        simulations.append(simulation)
        simulation = getattr(simulation, "baseline", None)

    # Work out every subsample before changing anything, so that a
    # simulation that cannot be subsampled leaves them all as they were.
    household_ids = np.asarray(simulations[0].populations["household"].ids)
    datasets: Dict[int, UKDataset] = {}
    subsamples = [
        _plan(each, household_ids, counts, quantize_weights, datasets)
        for each in simulations
    ]

    # Each simulation gets a new tracer of the same kind. Simulations that
    # shared a tracer share the new one. The old tracer is kept with its
    # replacement so that its id is not reused while this runs.
    tracers: Dict[int, Tuple[SimpleTracer, SimpleTracer]] = {}

    def new_tracer(old: SimpleTracer) -> SimpleTracer:
        if id(old) not in tracers:
            tracers[id(old)] = (old, type(old)())
        return tracers[id(old)][1]

    first = simulations[0]
    _apply(subsamples[0], first, new_tracer(first.tracer))

    # Replace each baseline with a subsampled copy rather than subsample it
    # in place: policyengine-core's ``clone`` shares a separate baseline, so
    # another simulation can hold this one and still hold every household.
    # The copy shares the baseline's arrays rather than copying them, so it
    # costs little memory; the old baselines stay in memory until nothing
    # holds them.
    copies = {id(first): first}
    for subsample in subsamples[1:]:
        baseline = subsample.simulation
        copy = _copy_sharing_arrays(baseline)
        _apply(subsample, copy, new_tracer(baseline.tracer))
        copies[id(baseline)] = copy
    for each in simulations:
        holder = copies[id(each)]
        baseline = getattr(holder, "baseline", None)
        if baseline is not None and id(baseline) in copies:
            holder.baseline = copies[id(baseline)]
    return first
