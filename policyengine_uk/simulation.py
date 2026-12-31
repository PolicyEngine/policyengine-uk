# Standard library imports
import os
import copy
import warnings
from calendar import isleap, leapdays
from contextlib import contextmanager, nullcontext
from importlib.metadata import version
from itertools import groupby
from typing import Dict, Iterable, NamedTuple, Optional, Union, Type, List

# Third-party imports
import numpy as np
import pandas as pd

# PolicyEngine core imports
from policyengine_core.data import Dataset
from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.enums import Enum as CoreEnum
from policyengine_core.errors import CycleError, SpiralError
from policyengine_core.periods import YEAR, Period, period as period_
from policyengine_core.parameters import Parameter
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_core.simulations.simulation import (
    _uprating_index_value,
)
from policyengine_core.tools.hugging_face import (
    download_huggingface_dataset,
    parse_hf_url,
)
from policyengine_core.tracers import FullTracer, SimpleTracer

from policyengine_uk.utils.dated_reforms import read_parameter_changes
from policyengine_uk.utils.uc_reclaim import (
    RECLAIM_VARIABLES,
    check_reclaim_calculation,
    check_reclaim_input,
    check_reclaim_start,
)
from policyengine_uk.utils.parameters import (
    check_parameter_not_removed,
    check_reform_names_no_removed_parameter,
    uk_fiscal_year_period,
)

# PolicyEngine UK imports
from policyengine_uk.data.dataset_schema import (
    UKMultiYearDataset,
    UKSingleYearDataset,
)
from policyengine_uk.data.entity_contract import (
    align_years,
    check_entity_tables,
    identifier_positions,
    whole_identifiers,
)
from policyengine_uk.utils.entered_fractions import (
    lost_fractions,
    mark_entry,
    move_marks,
    record_entered_fractions,
)
from policyengine_uk.utils.entity_ids import ENTITY_ID_VARIABLES, check_entity_ids
from policyengine_uk.utils.scenario import ConstructionReformState, Scenario
from policyengine_uk.data.economic_assumptions import (
    HOUSEHOLD_YEAR_SPECIFIC_INPUTS,
    BEREAVEMENT_SPLIT_INPUTS,
    STORED_HOUSEHOLD_TOTALS,
    ONE_YEAR_FACTS,
    YEAR_SPECIFIC_INPUTS,
    extend_single_year_dataset,
    reset_growthfactor_uprating,
    stored_total_uprating,
    uprating_input_fingerprint,
)
from policyengine_uk.data.dataset_sources import materialize_gcs_dataset_url
from policyengine_uk.data.core_route_checks import (
    check_identifiers,
    check_supplied_periods,
)
from policyengine_uk.data.energy_price_basis import core_dataset_energy_price_basis
from policyengine_uk.data.savings_income_projection import (
    SAVINGS_INCOME_PROJECTION_KEY,
    core_dataset_savings_income_projection,
    resolve_savings_income_projection,
)
from policyengine_uk.data.input_dataframe import (
    DATA_YEAR_KEY,
    dataset_from_input_dataframe,
    hold_identifiers_in,
    with_identifiers_in_each_year,
)
from policyengine_uk.data.isa_income import (
    ISA_INCOME_CONTRACT_KEY,
    MISSING_CONTRACT,
    ISA_INTEREST,
    SAVINGS_INTEREST,
    TAX_FREE_INTEREST,
    contract_envelope,
    contracts_for_years,
    has_isa_interest_detail_input,
    latest_input,
    normalized_dataset,
    read_h5_contract,
    read_object_contract,
    resolve_contracts,
    simulation_contract,
)
from policyengine_uk.data.capital_gains_projection import (
    CapitalGainsProjection,
    CGT_INPUTS,
    CGT_DATASET_INPUTS,
    CGT_INDEX_PATH,
    UnprojectedCarriedInterestWarning,
    UnusedCapitalGainsProjectionWarning,
    add_capital_gains_projection,
    capital_gains_application_metadata,
)
from policyengine_uk.data.entity_contract import IDENTIFIER_COLUMNS
from policyengine_uk.utils.dependencies import get_variable_dependencies
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.household_subset import WHOLE_POPULATION
from policyengine_uk.utils.input_dataframe_export import input_dataframe
from policyengine_uk.utils.measurement_branches import (
    drop_calculated_values,
    drop_calculated_years,
    retained_input_variables,
)
from policyengine_uk.utils.shared_calculations import (
    SHARED_CALCULATIONS,
    forget_shared_calculations,
)
from policyengine_uk.utils.subsample import subsample_simulation
from policyengine_uk.utils.uk_totals import PREFIX as UK_TOTAL_PREFIX
from policyengine_uk.utils.uk_totals import uk_total_columns
from policyengine_uk.utils.supplied_inputs import (
    SUPPLIED_INPUT_VARIABLES,
    _visible_branch_names,
    calculation_definition,
    copy_model_values,
    copy_other_populations,
    drop_missing_model_values,
    drop_missing_supplied_inputs,
    forget_replaced_model_values,
    keep_population_records,
    model_value_input_records,
)
from policyengine_uk.utils.entered_couples import COUPLE_INPUTS, join_couple_entries
from policyengine_uk.utils.state_pension import (
    ADDON_WEEKLY_BASE,
    COMPONENTS as PENSION_COMPONENTS,
    FLAT_SHARE,
    SPLIT_CACHE_INPUTS,
    SPLIT_INPUTS,
    has_reformed_pension_type,
    record_split_omissions,
)
from policyengine_uk.utils.unrelated_inputs import (
    after_move,
    answers_when_filling,
    before_move,
    carried_apart,
    carries_filled_rows,
    fill_rows,
    finish_run,
    forget_omission,
    has_omissions,
    households_being_filled,
    omissions_by_id,
    record_omissions_by_id,
    record_unrelated_omissions,
    households_told_so,
    separate_households,
    start_run,
    unrelated_rows,
    value_without_input,
)
from policyengine_uk.utils.stored_draws import (
    REGISTERED_DRAW_NAMES,
    STUDENT_LOAN_TAKE_UP,
    calculation,
    calculation_in_flight,
    check_boolean_input,
    check_draw_answer,
    check_new_draw_input,
    check_option_request,
    input_source,
)
from policyengine_uk.reforms import create_structural_reforms_from_parameters
from policyengine_uk.reforms.reforms import (
    HELPER_VARIABLES,
    as_it_was,
    definition_state,
    on_new_definition,
    switched_on_reforms,
    updates,
    use_restated_sums,
)
from policyengine_uk.parameters.gov.simulation.labour_supply_responses.aliases import (
    canonicalize_parameter_changes,
)

from .tax_benefit_system import (
    CountryTaxBenefitSystem,
    DEFAULT_DATASET_ENV_VAR,
    parameter_reads_calendar_years,
    reform_parameter_defines,
)


# What loading a single-year dataset reads without asking whether it is there:
# who lives where, and the region and age that bills, rents and student loans
# grow by.
NEEDED_TO_LOAD = (*IDENTIFIER_COLUMNS, "region", "age")


def _projects_data(situation, dataset) -> bool:
    """Whether building from this source projects a dataset's later years.

    ``extend_single_year_dataset`` projects a single-year dataset from the
    parameters: one read from a file or URL (including the default dataset),
    a ``UKSingleYearDataset`` or a policyengine-core ``Dataset``. A situation,
    a DataFrame and a multi-year dataset are taken as given.
    """
    if situation is not None:
        return False
    return not isinstance(dataset, (pd.DataFrame, UKMultiYearDataset))


def _scenario_assignments(scenario) -> list:
    """A scenario's statutory-timeline changes: ``parameter_changes``, then
    each of its ``dated_reforms``, in order."""
    assignments = []
    if scenario.parameter_changes:
        assignments += read_parameter_changes(
            _canonical_parameter_paths(scenario.parameter_changes),
            calendar_years=parameter_reads_calendar_years(),
        )
    assignments += scenario.dated_assignments(order_start=len(assignments))
    return assignments


def _pending_overrides(dated_reforms) -> list:
    """The changes a scenario's reform dicts leave to its modifier, such as a
    ``"2027-01-01"`` key (see ``policyengine_uk.utils.dated_reforms``)."""
    pending = []
    for dated in dated_reforms or ():
        _, overrides = dated.read(
            reform_parameter_defines(),
            calendar_years=parameter_reads_calendar_years(),
        )
        pending += overrides
    return pending


def _canonical_parameter_paths(changes: dict) -> dict:
    """Changes keyed by canonical parameter paths (labour supply aliases)."""
    return canonicalize_parameter_changes(changes)


class _InputKeyLog(set):
    """A simulation's record of accepted input writes.

    policyengine-core records each input in the simulation's
    ``_user_input_keys`` as (variable, branch, period). ``Holder._set`` adds
    the key once it has stored the value, again when it replaces one, and on
    every route: ``Simulation.set_input``, ``Holder.set_input``, a
    ``set_input`` helper, another thread. A value core does not store adds
    no key: one ``Simulation.set_input`` gets for a period after the
    variable's end, one for a neutralized variable, or one for a sub-period
    that a ``set_input`` helper skips because it already holds an input.
    This set also adds each key to the logs of operations recording writes
    to its variable or to the whole simulation. ``Holder.delete_arrays``
    removes the keys of the inputs it deleted, on every route too. ``changes``
    counts the inputs stored and the deletions of inputs.

    An accepted pension amount replaces any row omissions in a situation.
    Each accepted capital gains input also records its origin. A copy or
    pickle of the registry is a plain set. A deep copy binds its own callback
    when it next accesses the record.
    """

    def __init__(self, keys, logs, record_input, inputs_deleted):
        super().__init__(keys)
        self.logs = logs
        self.record_input = record_input
        self.inputs_deleted = inputs_deleted
        self.changes = 0

    def add(self, key) -> None:
        super().add(key)
        self.changes += 1
        origin = None
        if self.logs:
            for variable, stored, moved_origin in tuple(self.logs.values()):
                if variable is None or variable == key[0]:
                    stored.add(key)
                    if moved_origin is not None:
                        origin = moved_origin
        self.record_input(*key, origin)

    def difference_update(self, *others) -> None:
        count = len(self)
        super().difference_update(*others)
        # Core calls this for every deletion, of calculated values too.
        if len(self) < count:
            self.changes += 1
            self.inputs_deleted()

    def __reduce__(self):
        return set, (list(self),)


# The logs (see _InputKeyLog) of the reforms or scenario modifiers running,
# by the id of the simulation they apply to, while they do.
# Kept outside the simulation, because core's clone copies its __dict__:
# a clone or branch made while a reform runs must not log for it.
_input_key_logs: Dict[int, dict] = {}


class _CgtOrigin(NamedTuple):
    """The provenance of a physical input or a completed calculation."""

    record: dict
    # Completed ordinary defaults record their effective definition. A cached
    # answer follows its write sequence in its own tier. An input follows
    # Core's record of the input in that tier, which survives reform replay.
    sequence: Optional[int] = None
    definition: Optional[dict] = None


def _period_length(period: Period) -> int:
    """Count days for move ordering, including periods past year 9999."""
    if period.unit == "eternity":
        return 0
    if period.unit == "day":
        return period.size

    def ordinal(instant):
        year, month, day = instant
        days_before_month = (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)
        return (
            (year - 1) * 365
            + leapdays(1, year)
            + days_before_month[month - 1]
            + (month > 2 and isleap(year))
            + day
        )

    return ordinal(period.stop) - ordinal(period.start) + 1


def _snapshot_default_stores(holder, periods):
    """Snapshot physical default slots, including neutralized donor stores.

    Core's public get_array can synthesize neutralized defaults. Keep the
    storage-layout dependency here: detach memory arrays and pin disk metadata
    before a recipient input handler can invalidate the live donor.
    """
    memory = holder._memory_storage
    disk = None
    requests = []
    for requested in periods:
        amount = memory._arrays.get(f"default:{requested}")
        if amount is not None:
            amount = amount.copy()
        else:
            if holder._disk_storage is None:
                raise ValueError(f"No default donor value remains for {requested}.")
            if disk is None:
                disk = holder._disk_storage.clone()
        requests.append((requested, amount))
    return disk, requests


# Simulation.calculate: a variable that is not a stored draw read in a
# simulation built from data.
_UNCHECKED = object()


# Cache for fully-loaded, uprated, enum-pre-encoded multi-year datasets keyed
# by URL and, when selected, the CGT projection fingerprint and runtime.
# Avoids repeating HDF5 reading (0.84s), uprating (0.69s) and enum
# encoding (0.67s) on every Simulation() call after the first.
_url_dataset_cache: dict = {}
# The uprating fingerprint of current law, for each CGT projection selection
# (None: no projection), computed once. Only datasets uprated under current
# law are cached: a simulation whose uprating inputs differ builds its own.
_current_law_uprating_fingerprints: dict = {}


def _current_law_uprating_fingerprint(capital_gains_projection) -> str:
    key = (
        None
        if capital_gains_projection is None
        else capital_gains_projection.fingerprint
    )
    if key not in _current_law_uprating_fingerprints:
        system = (
            CountryTaxBenefitSystem()
            if capital_gains_projection is None
            else CountryTaxBenefitSystem(
                capital_gains_projection=capital_gains_projection
            )
        )
        _current_law_uprating_fingerprints[key] = uprating_input_fingerprint(
            system.parameters
        )
    return _current_law_uprating_fingerprints[key]


def get_default_dataset_url() -> str:
    dataset_url = os.environ.get(DEFAULT_DATASET_ENV_VAR)
    if dataset_url:
        return dataset_url
    raise ValueError(
        "Simulation() requires an explicit dataset when no situation is provided. "
        f"Pass dataset=..., or set {DEFAULT_DATASET_ENV_VAR} to opt into a default dataset."
    )


def _pre_encode_enum_columns(
    dataset: UKMultiYearDataset, tbs: "CountryTaxBenefitSystem"
) -> None:
    """Convert string enum columns in a dataset to int16 in-place.

    Run once before caching; subsequent loads use encode()'s fast integer path.
    Also stores a mapping of column name -> possible_values on each
    UKSingleYearDataset so callers can decode back to strings when needed.
    """
    for year in dataset.years:
        single_year = dataset[year]
        enum_columns: dict = {}
        for table_name in single_year.table_names:
            table = getattr(single_year, f"_{table_name}")
            for col_name in list(table.columns):
                if col_name not in tbs.variables:
                    continue
                var_def = tbs.variables[col_name]
                if var_def.value_type != CoreEnum:
                    continue
                arr = table[col_name].values
                if not isinstance(arr, np.ndarray):
                    arr = np.asarray(arr, dtype=object)
                if arr.dtype.kind in ("i", "u"):
                    # Already integer - record possible_values if not yet seen
                    enum_columns[col_name] = var_def.possible_values
                    continue
                encoded = var_def.possible_values.encode(arr)
                table[col_name] = encoded.view(np.ndarray).astype(np.int16)
                enum_columns[col_name] = var_def.possible_values
        single_year._enum_columns = enum_columns


def _detached_from(
    dataset: UKMultiYearDataset, source: UKMultiYearDataset
) -> UKMultiYearDataset:
    """``dataset`` with year objects of its own, and its own copy of every
    table it shares with ``source``.

    ``_pre_encode_enum_columns`` changes the tables and year objects it is
    given. ``align_years`` and an additive ``normalized_dataset`` return the
    source's own year objects and tables, so the loader encodes this instead,
    and the caller's dataset keeps its stored tables. A table ``source`` does
    not hold, such as one ``normalized_dataset`` copied, is not copied again.
    """
    shared = {id(table) for year in source.years for table in source[year].tables}
    detached = copy.copy(dataset)
    detached.datasets = {}
    for year, single_year in dataset.datasets.items():
        single_year = copy.copy(single_year)
        for name, table in zip(single_year.table_names, single_year.tables):
            if id(table) in shared:
                setattr(single_year, name, table.copy())
        detached.datasets[year] = single_year
    return detached


def _copy_or_share(value):
    """A deep copy, or the value itself where Python can't copy it (a lock)."""
    try:
        return copy.deepcopy(value)
    except TypeError:
        return value


def _separate_copy(dataset):
    """A copy of a UK dataset with year objects, tables, columns and metadata
    of its own.

    Each column is copied in full. A shallow copy would share its memory, and
    a write through ``Series.array`` reaches shared memory in pandas 3 too.
    ``DataFrame.copy`` leaves the row labels shared, so those are copied as well.
    It also copies a table's ``attrs`` and stops at one that can't be copied, so
    they are copied here one by one, and such a one is shared.
    """
    if isinstance(dataset, UKMultiYearDataset):
        years = dataset.datasets.values()
    else:
        years = [dataset] if isinstance(dataset, UKSingleYearDataset) else []
    # deepcopy takes what this holds for an object in place of copying it.
    tables = {}
    for year in years:
        for table in year.tables:
            separate = pd.DataFrame(table, copy=True)
            separate.index = table.index.copy(deep=True)
            separate.attrs = {
                key: _copy_or_share(note) for key, note in table.attrs.items()
            }
            tables[id(table)] = separate
    return copy.deepcopy(dataset, tables)


class Simulation(CoreSimulation):
    """UK-specific simulation class for calculating tax and benefit outcomes.

    Extends the core simulation functionality with UK-specific features
    and data handling capabilities.
    """

    default_input_period: int = 2025
    default_calculation_period: int = 2025
    baseline: "Simulation"

    calculated_periods: List[str] = []
    _variable_dependencies: Dict[str, List[str]] = None
    dataset = None
    # True when built from survey or other microdata rather than a situation
    # dictionary. Variables that impute unobserved detail across a population
    # (such as months_since_last_birthday) read it through
    # utils.data_source.built_from_data; unlike the sum of weights, it stays
    # true for a region or constituency filtered from the data. The builders
    # set it, so rebuilding a simulation in place keeps it right.
    built_from_dataset: bool = False
    # True when part of the scenario is applied before data load, so the
    # parameters the data is built with may not be current law's. Such a
    # simulation neither reads nor writes the URL dataset cache.
    _scenario_before_data_load: bool = False
    # Arguments only a subclass's constructor takes, for the baseline of its
    # own type that a simulation with a reform builds.
    _baseline_options: dict = {}

    def __init__(
        self,
        scenario: Optional[Scenario] = None,
        situation: Optional[Dict] = None,
        dataset: Optional[
            Union[
                pd.DataFrame,
                str,
                os.PathLike,
                UKSingleYearDataset,
                UKMultiYearDataset,
            ]
        ] = None,
        trace: bool = False,
        reform: Dict | Type[Reform] | tuple = None,
        capital_gains_projection: CapitalGainsProjection | None = None,
    ):
        """Initialize a UK simulation.

        Args:
            scenario: A Scenario object defining a modification to the simulation
            situation: A dictionary describing the situation to simulate
            dataset: Data source - can be DataFrame, URL string, or Dataset object
            trace: Whether to enable detailed tracing of calculations
            reform: A parameter-change dict, a structural Reform class, or
                a tuple of these applied in order (see Scenario.from_reform)
            capital_gains_projection: Optional common baseline gains projection,
                shared with the reform's baseline. Omit to retain GDP per capita.
        """
        self._defer_uc_health_warning = True
        self._cgt_input_provenance = {}
        self._cgt_calculation_provenance = {}
        self._cgt_default_cutoffs = {}
        self._cgt_defaulted_periods = set()
        self._cgt_calculation_depth = 0
        self._external_input_change_pending = False
        self._cgt_operation_inputs = set()
        self._cgt_warned_unused = False
        self._cgt_warning_enabled = False
        # Initialize tax-benefit rules
        self.tax_benefit_system = (
            CountryTaxBenefitSystem()
            if capital_gains_projection is None
            else CountryTaxBenefitSystem(
                capital_gains_projection=capital_gains_projection
            )
        )

        # Migrate Reform to Scenario

        if reform is not None:
            scenario = Scenario.from_reform(reform)
        # Only a construction-time reference: preserve the existing reading
        # of this scenario's single-day leftovers while rejecting unreadable
        # overrides from a user modifier's separate from_reform call.
        self._building_dated_reforms = scenario.dated_reforms if scenario else None
        self._construction_reform_state = None
        # The variables as they were before the scenario's modifier, while it
        # runs (_install_switched_on_reforms).
        self._tracks_reform_switches = False
        self._variables_before_modifier = None
        self._definitions_before_modifier = None
        self._installs_each_reform = False
        self._installed_reforms = frozenset()

        self.branch_name = "default"
        self.invalidated_caches = set()
        self.debug: bool = False
        self.trace: bool = trace
        self.tracer: SimpleTracer = SimpleTracer() if not trace else FullTracer()
        self.opt_out_cache: bool = False
        self.max_spiral_loops: int = 10
        self.memory_config = None
        self._data_storage_dir: Optional[str] = None
        self.disable_economic_assumptions: bool = False

        self.branches: Dict[str, Simulation] = {}

        # What the scenario applies before the data is built and after it. A
        # scenario is one or the other; a sum of scenarios applied at
        # different times runs each part's modifier at the part's own time.
        before_data_load, after_data_load = (
            scenario.parts_by_data_load() if scenario is not None else (None, None)
        )
        self._scenario_before_data_load = before_data_load is not None

        # A scenario's parameter changes rebuild the parameters from the
        # statutory tree, so they come before its modifier, whose edits a
        # rebuild would discard. A sum's parameter changes all come with its
        # before-load part. Without one, they come before the data is built
        # when they change what the dataset's uprating reads (a growth rate,
        # say), so the data's projected years follow them; otherwise just
        # after.
        after_parameters_before_data = (
            before_data_load is None
            and after_data_load is not None
            and _projects_data(situation, dataset)
            and self._scenario_changes_uprating_inputs(after_data_load)
        )
        if before_data_load is not None:
            self.apply_scenario_parameters(before_data_load)
            self._construction_reform_state = ConstructionReformState(self)
            if before_data_load.simulation_modifier is not None:
                before_data_load.simulation_modifier(self)
            self._construction_reform_state.observe_user_edits(self)
        elif after_parameters_before_data:
            self.apply_scenario_parameters(after_data_load)
        self._refresh_capital_gains_projection()
        # Build simulation from appropriate source
        if situation is not None:
            self.build_from_situation(situation)
        elif isinstance(dataset, (str, os.PathLike)):
            self.build_from_dataset_source(dataset)
        elif isinstance(dataset, pd.DataFrame):
            self.build_from_dataframe(dataset)
        elif isinstance(dataset, Dataset):
            self.build_from_dataset(dataset)
        elif isinstance(dataset, UKSingleYearDataset):
            self.build_from_single_year_dataset(dataset)
        elif isinstance(dataset, UKMultiYearDataset):
            self.build_from_multi_year_dataset(dataset)
        elif dataset is None:
            self.build_from_dataset_source(get_default_dataset_url())
        else:
            raise ValueError(f"Unsupported dataset type: {dataset.__class__}")

        # Parameter changes that leave the data's uprating alone come here,
        # before the steps below that read the parameters: the Universal
        # Credit rebalancing inputs and the structural reforms switched on by
        # parameters. Changes a scenario's modifier makes after data load
        # (including single-day reform-dict keys) leave the data as built.
        if after_data_load is not None and not after_parameters_before_data:
            self.apply_scenario_parameters(after_data_load)
        if self._construction_reform_state is None and self._building_dated_reforms:
            self._construction_reform_state = ConstructionReformState(self)

        # Universal Credit reform (July 2025). Needs closer integration in the baseline,
        # but adding here for ease of toggling on/off via the 'active' parameter.
        from policyengine_uk.scenarios import universal_credit_july_2025_reform

        universal_credit_july_2025_reform.simulation_modifier(self)

        # Apply structural modifiers

        self.tax_benefit_system.reset_parameter_caches()

        # Apply structural reforms based on parameters. Core applies a reform
        # to the tax-benefit system, so reforms that set inputs (such as
        # disable_simulated_benefits and adjust_budgets) reach the simulation
        # through it. Core's own constructor sets this link; this one does not
        # call it, so set it here (apply_reform also sets it for each reform).
        self.tax_benefit_system.simulation = self
        structural_reform = create_structural_reforms_from_parameters(
            self.tax_benefit_system.parameters,
            period_(self.default_input_period),
            _pending_overrides(self._building_dated_reforms),
        )
        self.apply_reform(structural_reform)
        self._installed_reforms = structural_reform.installed
        # From here a call can switch on a reform that the constructor did not
        # install. The baseline is copied after this, so that it tracks them too.
        self._tracks_reform_switches = True

        self.move_values("capital_gains", "capital_gains_before_response")
        self.move_values("employment_income", "employment_income_before_lsr")
        self.move_values(
            "employee_pension_contributions",
            "employee_pension_contributions_reported",
        )
        # Dataset totals must not mask journey-based fare policy formulas.
        # The reported amount remains available for legacy data and Wales.
        self.move_values("bus_fare_spending", "bus_fare_spending_reported")

        self.input_variables = self.get_known_variables()

        if scenario is not None:
            # Of this simulation's own type, as the clone below is, so a
            # Microsimulation's baseline returns weighted results.
            self.baseline = type(self)(
                scenario=None,
                situation=situation,
                dataset=dataset,
                trace=trace,
                capital_gains_projection=capital_gains_projection,
                **self._baseline_options,
            )
        else:
            # Finish framework input invalidation before copying the baseline.
            if self._external_input_change_pending:
                self._refresh_calculated_values()
            self.baseline = self.clone()
        # Whether this simulation may differ from its baseline: it was built
        # with a reform, whose baseline is a separate current-law simulation,
        # or was changed after it was built (apply_reform,
        # drop_computed_arrays), when its baseline is the copy made here.
        # Branches copy it. Dropping the computed arrays of a branch sharing
        # its parent's tax-benefit system marks it only where its parent is
        # marked, and never removes a mark.
        self.changed_from_baseline = scenario is not None
        self.baseline.changed_from_baseline = False
        self.baseline._cgt_warning_enabled = False
        self.baseline._defer_uc_health_warning = False
        self.baseline._building_dated_reforms = None
        self.baseline._construction_reform_state = None

        self.calculated_periods = []

        if after_data_load is not None:
            if self._construction_reform_state is not None:
                self._construction_reform_state.refresh_framework(self)
            if after_data_load.simulation_modifier is not None:
                with (
                    self._preserve_stored_inputs(),
                    self._track_reform_switches(install_each=True),
                ):
                    after_data_load.simulation_modifier(self)
                self._refresh_calculated_values()
        self._refresh_capital_gains_projection()
        self._capture_cgt_supplied_inputs()
        self._update_split_exports()
        self._cgt_warning_enabled = True
        from policyengine_uk.scenarios.uc_reform import warn_shadowed_lcwra_reform

        self._defer_uc_health_warning = False
        self._building_dated_reforms = None
        self._construction_reform_state = None
        warn_shadowed_lcwra_reform(self)

    def _refresh_capital_gains_projection(self) -> None:
        projection = self.tax_benefit_system.capital_gains_projection
        if self.disable_economic_assumptions and projection is not None:
            raise ValueError(
                "An explicit capital gains projection cannot be combined with "
                "no_economic_assumptions. Omit the projection to freeze economic assumptions."
            )
        # Scenario modifiers may edit growth or generated indices after the
        # normal processing, including plain-dict Reform overrides.
        add_capital_gains_projection(self.tax_benefit_system.parameters, projection)
        self.tax_benefit_system.reset_parameter_caches()

    @contextmanager
    def _record_stored_inputs(
        self, variable: Optional[str] = None, *, moved_origin: Optional[dict] = None
    ):
        """Record actual stores, including overwrites and custom input routes."""
        logs = _input_key_logs.setdefault(id(self), {})
        stored = set()
        logs[id(stored)] = (variable, stored, moved_origin)
        keys = getattr(self, "_user_input_keys", None)
        if keys is None:
            self._user_input_keys = set()
        else:
            keys.logs = logs
        try:
            yield stored
        finally:
            del logs[id(stored)]
            if not logs:
                del _input_key_logs[id(self)]

    @contextmanager
    def _preserve_stored_inputs(self):
        """Name inputs an operation stores and retains, for later resets."""
        with self._record_stored_inputs() as stored:
            yield
        # Preserve the existing construction/reform input-name contract.
        # Later direct stores are also retained by retained_input_variables;
        # calculated values do not become inputs. An operation that raises
        # names nothing it stored itself (a reform it applied first has named
        # its own). Assign a new list: a clone or branch shares its parent's.
        input_variables = getattr(self, "input_variables", None)
        if input_variables is not None:
            branches = set(self._get_visible_branch_names())
            supplied = {
                name
                for name, branch, _ in stored & self._user_input_keys
                if branch in branches
            }
            added = sorted(supplied - set(input_variables))
            if added:
                self.input_variables = list(input_variables) + added

    @contextmanager
    def _track_reform_switches(self, install_each=False):
        """Share one set of original definitions across a scenario or tuple.

        The switches are installed when the call ends. ``install_each`` also
        installs them after each reform within it, as the constructor does, so
        that the next one builds on the switched formula.
        """
        if not self._tracks_reform_switches:
            # The constructor selects the reforms from the parameters itself.
            yield
            return
        if self._variables_before_modifier is not None:
            # Core calls apply_reform again for each entry of a tuple.
            yield
            if self._installs_each_reform:
                self._install_switched_on_reforms()
            return
        # A branch that shares the system follows the constructor it is made in.
        parent = getattr(self, "parent_branch", None)
        self._installs_each_reform = install_each or (
            parent is not None
            and parent.tax_benefit_system is self.tax_benefit_system
            and parent._variables_before_modifier is not None
            and parent._installs_each_reform
        )
        self._variables_before_modifier = self.tax_benefit_system.variables.copy()
        try:
            self._definitions_before_modifier = {
                name: definition_state(variable)
                for name, variable in self._variables_before_modifier.items()
            }
            yield
            self._install_switched_on_reforms()
        finally:
            self._variables_before_modifier = None
            self._definitions_before_modifier = None

    def apply_reform(self, reform: dict | tuple | Type[Reform]) -> None:
        """Apply a runtime reform while keeping generated CGT assumptions coherent."""
        check_reform_names_no_removed_parameter(reform)
        # Reforms that set inputs (disable_simulated_benefits, adjust_budgets)
        # reach the simulation through its tax-benefit system's link. A clone
        # or branch may share its parent's system, so link the system to this
        # simulation while the reform is applied, then restore the link.
        system = self.tax_benefit_system
        linked = getattr(system, "simulation", None)
        system.simulation = self
        try:
            with self._track_reform_switches(), self._preserve_stored_inputs():
                super().apply_reform(reform)
                self._refresh_capital_gains_projection()
        finally:
            if linked is not None:
                system.simulation = linked
        use_restated_sums(self.tax_benefit_system.variables)
        self._update_split_exports()
        # A reform applied to a built simulation changes it from its baseline.
        if self.compares_with_current_law:
            self.changed_from_baseline = True

    def _install_switched_on_reforms(self) -> None:
        """Install the dated reforms switched on by a reform or scenario.

        The constructor installs the reforms its parameters switch on before
        it runs a scenario's modifier. A reform class, or a function that
        edits the parameters, can switch on one of ``PERIOD_AWARE_REFORMS``
        only when the modifier runs. It is installed here on the variables as
        they were before the modifier, and then each variable the modifier
        has added, replaced or removed is put back. One that the modifier
        updated without a formula of its own takes the reform's
        (``on_new_definition``). So the result is as if the reform had been
        switched on first, as a dictionary switches it on. Reforms that set
        inputs run once, in the constructor. It runs at the end of the call, in
        the constructor also after each reform the modifier applies, and before
        anything a modifier calculates or branches, so that it reads reformed
        amounts.

        Where a marriage reform came as a class in an earlier call, its switch
        installs nothing beside it: the class stays as it was supplied, and
        reads only the rate from the parameters.
        """
        before = getattr(self, "_variables_before_modifier", None)
        if before is None:
            # A branch made earlier in the modifier shares its parent's system.
            parent = getattr(self, "parent_branch", None)
            if (
                parent is not None
                and parent.tax_benefit_system is self.tax_benefit_system
            ):
                installed = parent._installed_reforms
                parent._install_switched_on_reforms()
                if parent._installed_reforms != installed:
                    self._installed_reforms = parent._installed_reforms
                    self._invalidate_all_caches()
            return
        system = self.tax_benefit_system
        # Sums the modifier states apply with or without a new reform.
        use_restated_sums(system.variables)
        switched_on = switched_on_reforms(
            system.parameters, period_(self.default_input_period)
        )
        new = {
            switch: reform
            for switch, reform in switched_on.items()
            if switch not in self._installed_reforms
            and HELPER_VARIABLES.get(switch) not in before
        }
        if not new:
            return
        variables = system.variables
        modified = variables.copy()
        states = self._definitions_before_modifier
        original = {
            name: as_it_was(variable, states[name]) for name, variable in before.items()
        }
        variables.clear()
        variables.update(original)
        for reform in new.values():
            reform.apply(system)
        self._variables_before_modifier = variables.copy()
        self._definitions_before_modifier = {
            name: definition_state(variable) for name, variable in variables.items()
        }
        self._installed_reforms = self._installed_reforms.union(new)
        for name in before.keys() - modified.keys():
            del variables[name]
        variables.update(
            {
                name: (
                    on_new_definition(variable, original[name], variables[name])
                    if name in before and updates(variable, before[name])
                    else variable
                )
                for name, variable in modified.items()
                if original.get(name) is not variable
            }
        )
        use_restated_sums(variables)
        self._invalidate_all_caches()

    def _update_split_exports(self):
        """Keep a reform's export exclusions local to this simulation."""
        dataset = getattr(self, "dataset", None)
        if isinstance(dataset, UKSingleYearDataset):
            years = {int(dataset.time_period): dataset}
        elif isinstance(dataset, UKMultiYearDataset):
            years = dataset.datasets
        else:
            return
        for year, single in years.items():
            if not all(name in single._person for name in SPLIT_INPUTS):
                continue
            # A reform can remove a split variable as well as switch it off.
            variables = self.tax_benefit_system.variables
            excluded = any(
                name not in variables
                or variables[name].is_neutralized
                or self._abolished(name, period_(year))
                for name in SPLIT_INPUTS
            )
            if single._split_excluded == excluded:
                continue
            # Year objects and tables can be shared with the baseline,
            # other branches and the dataset cache. Keep the raw tables.
            single = copy.copy(single)
            single._split_excluded = excluded
            if isinstance(dataset, UKSingleYearDataset):
                self.dataset = single
            else:
                if self.dataset is dataset:
                    self.dataset = copy.copy(dataset)
                    self.dataset.datasets = years.copy()
                self.dataset.datasets[year] = single

    def drop_computed_arrays(self) -> int:
        """Drop every calculated value, as core does, and mark a built
        simulation as changed from its baseline: core advises the drop after
        a change to a simulation's parameters, and policyengine.py drops
        after each step that changes a built simulation (its _apply_step).

        A branch sharing its parent's tax-benefit system has its parent's
        rules, so the drop marks it only where its parent is marked. Formulas
        drop the values of such branches to calculate with other inputs. The
        drop never removes a mark: apply_reform on a branch changes the shared
        system and marks only the branch. To change parameters on a branch,
        make it with ``get_branch(name, clone_system=True)``; the drop marks a
        branch with its own system."""
        dropped = super().drop_computed_arrays()
        forget_shared_calculations(self)
        self.__dict__.pop("_state_pension_split_decisions", None)
        self._forget_cgt_default_records()
        parent = getattr(self, "parent_branch", None)
        if parent is not None and parent.tax_benefit_system is self.tax_benefit_system:
            changed = getattr(parent, "changed_from_baseline", False)
        else:
            changed = self.compares_with_current_law
        if changed:
            self.changed_from_baseline = True
        return dropped

    def _invalidate_all_caches(self) -> None:
        super()._invalidate_all_caches()
        forget_shared_calculations(self)
        self.__dict__.pop("_state_pension_split_decisions", None)
        if not self.read_only:
            self._forget_cgt_default_records()

    def _refresh_store_history(self) -> None:
        """Record retained stores after an idle calculated-value cleanup."""
        if self._calculations_in_flight or calculation_in_flight():
            return
        self._get_store_history().prune()
        # This records storage inputs, including retained raw split overrides,
        # without promoting them into the UK's supplied-input registry.
        for population in self.populations.values():
            for holder in population._holders.values():
                holder._record_inputs()

    def _refresh_calculated_values(self) -> None:
        drop_calculated_values(self)
        self.__dict__.pop("_state_pension_split_decisions", None)
        self._refresh_store_history()
        self._external_input_change_pending = False

    @property
    def _user_input_keys(self) -> set:
        try:
            keys = self.__dict__["_user_input_keys"]
        except KeyError:
            raise AttributeError("_user_input_keys") from None
        if keys is not None and not isinstance(keys, _InputKeyLog):
            self._user_input_keys = keys
            return self.__dict__["_user_input_keys"]
        return keys

    @_user_input_keys.setter
    def _user_input_keys(self, keys) -> None:
        if keys is not None:
            logs = _input_key_logs.get(id(self), ())
            keys = _InputKeyLog(
                keys,
                logs,
                self._record_input,
                lambda: forget_shared_calculations(self),
            )
        self.__dict__["_user_input_keys"] = keys

    @_user_input_keys.deleter
    def _user_input_keys(self) -> None:
        try:
            del self.__dict__["_user_input_keys"]
        except KeyError:
            raise AttributeError("_user_input_keys") from None

    def delete_arrays(self, variable: str, period: Period = None) -> None:
        # Core removes the keys of inputs actually deleted, including on
        # branches. Deleting just a calculated value leaves the count intact.
        inputs = getattr(self, "_user_input_keys", None) or ()
        input_count = len(inputs)
        refresh = False
        if (
            variable in SPLIT_CACHE_INPUTS
            and not self._external_input_change_pending
            and getattr(self, "input_variables", None) is not None
        ):
            # Check before deletion so removing the last split input also
            # invalidates any calculated values that used it.
            refresh = (
                bool(getattr(self, "_state_pension_split_decisions", None))
                or self._has_split_input_to_refresh()
            )
        holder = self.get_holder(variable) if refresh else None
        stored_before = holder._stored_keys() if holder is not None else None
        try:
            super().delete_arrays(variable, period)
        finally:
            forget_shared_calculations(self)
            # A reformed type can depend on any input. During a calculation
            # keep the narrower rule above, including on marginal-rate branches.
            if (holder is not None and stored_before != holder._stored_keys()) or (
                len(inputs) < input_count and not calculation_in_flight()
            ):
                self._external_input_change_pending = True
        # From policyengine-core 3.32.27 (policyengine-core#561) the deletion
        # forgets the input records of the values it removes, but not records
        # that a population rebuild left with no stored value
        # (policyengine-core#605). Core can refill the period with a derived
        # value. Removing the obsolete key keeps the input record consistent
        # with the current holders.
        # Inspect storage after core's deletion to honour period containment
        # and the current branch, ancestor branches and default branch.
        drop_missing_supplied_inputs(self, variable)
        # A value stored later in a period whose model value (set_model_value)
        # is gone is supplied, even one equal to the deleted value.
        drop_missing_model_values(self, variable)
        self._forget_adopted_input_name(variable)
        if variable in CGT_DATASET_INPUTS:
            self._forget_cgt_default_records([variable], period)

    def _forget_adopted_input_name(self, variable: str) -> None:
        """Stop exporting an input taken with another simulation's populations
        once none of its supplied values is left: a value the model stores
        later (``set_model_value``) would be written as a supplied one."""
        adopted = getattr(self, "_adopted_names", None) or ()
        model_values = getattr(self, "_model_values", None) or {}
        if variable not in adopted or any(
            key[0] == variable and key not in model_values
            for key in self._user_input_keys or ()
        ):
            return
        self._adopted_names = adopted - {variable}
        self.input_variables = [
            name for name in self.input_variables if name != variable
        ]

    def _has_split_input_to_refresh(self) -> bool:
        """Check replay keys when deletion may affect the pension split."""
        branches = _visible_branch_names(self)
        # During conversion a Core Dataset interprets unknown attributes as
        # requests to load columns. Only UK multi-year data fix the data year.
        years = (
            self.dataset.years if isinstance(self.dataset, UKMultiYearDataset) else None
        )
        data_period = period_(min(years)) if years else None
        return any(
            name in (FLAT_SHARE, ADDON_WEEKLY_BASE)
            and branch in branches
            and (data_period is None or stored_period == data_period)
            and self.get_holder(name)._stores_user_input(stored_period, branch)
            for name, branch, stored_period in getattr(self, "_user_input_keys", None)
            or ()
        )

    def build_from_populations(self, populations) -> None:
        """Build this simulation on ``populations``.

        If another simulation made them, this one takes a copy of them, and of
        that simulation's dataset and what it records about the data
        (``_adopt_data_records``). Inputs set later on either simulation, and
        later changes to its dataset, do not reach the other. Branches made of
        the replaced populations are dropped. ``baseline`` keeps the population
        it had.

        Raises:
            ValueError: If either simulation is a household subset
                (``utils.household_subset``), which describes only some of its
                dataset's households, if the populations come from more than
                one simulation, from one that has since replaced them, or
                from a simulation of policyengine-core's own
                class, which lacks the records this one needs, or if they come
                from a branch with inputs of its own that this simulation
                would not read.

        If it raises any error, this simulation is left as it was.
        """
        before = self.__dict__.copy()
        try:
            self._install_populations(populations)
        except BaseException:
            # The steps below give this simulation new records and leave the
            # old ones unchanged, so putting the old ones back undoes them.
            self.__dict__.clear()
            self.__dict__.update(before)
            raise

    def _install_populations(self, populations) -> None:
        """The steps of ``build_from_populations``. They replace what this
        simulation holds and never edit it in place."""
        donor = self._donor_of(populations)
        previous = getattr(self, "populations", {})
        previous_holders = {
            name: holder
            for population in previous.values()
            for name, holder in population._holders.items()
            if name in CGT_DATASET_INPUTS
        }
        # Take a copy of what another simulation made, so that neither changes
        # the other's values or records.
        populations, adopted = copy_other_populations(self, populations)
        if donor is not None:
            self._check_branch_inputs(donor, adopted)
            # keep_population_records replays these observations for the new people.
            self.__dict__.pop("_pending_leave_inputs", None)
            if "_pending_leave_inputs" in donor.__dict__:
                self._pending_leave_inputs = copy.deepcopy(donor._pending_leave_inputs)
        super().build_from_populations(populations)
        forget_shared_calculations(self)
        self.__dict__.pop("_state_pension_split_decisions", None)
        # Formulas read the fast cache, so drop what it holds for the replaced
        # populations, as _start_new_population does.
        if getattr(self, "_fast_cache", None) is not None:
            self._fast_cache = {}
        # Keep the records of inputs and model values (set_model_value) of
        # the values the new populations hold, and only those: an equal value
        # a rebuild stores later (from a situation or a frame) is supplied.
        keep_population_records(self, adopted)
        self._has_unrelated_omissions = any(
            has_omissions(holder)
            for population in populations.values()
            for holder in population._holders.values()
        )
        unchanged = {
            name
            for population in populations.values()
            for name, holder in population._holders.items()
            if previous_holders.get(name) is holder
        }
        self._cgt_input_provenance = {
            name: records
            for name, records in self._cgt_input_provenance.items()
            if name in unchanged
        }
        self._cgt_calculation_provenance = {
            name: records
            for name, records in self._cgt_calculation_provenance.items()
            if name in unchanged
        }
        self._cgt_default_cutoffs = {
            key: cutoff
            for key, cutoff in self._cgt_default_cutoffs.items()
            if key[0] in unchanged
        }
        self._cgt_defaulted_periods = {
            (name, period)
            for name, period in self._cgt_defaulted_periods
            if name in unchanged
        }
        if adopted or any(
            previous.get(key) is not pop for key, pop in populations.items()
        ):
            self._cgt_operation_inputs = set()
            self._cgt_warned_unused = False
            # They hold the replaced populations, or results for them.
            self.branches = {}
            # A trace starts again, unless a formula takes the people while it
            # runs: then the calculations around it still have to end in it.
            tracer = getattr(self, "tracer", None)
            if isinstance(tracer, FullTracer) and tracer.trees and not tracer.stack:
                self.tracer = FullTracer()
        if isinstance(donor, Simulation):
            self._adopt_data_records(donor)
        self._capture_cgt_supplied_inputs(donor)

    def _check_branch_inputs(self, donor: CoreSimulation, adopted) -> None:
        """Refuse inputs copied from ``donor`` that this simulation would not
        read as ``donor`` does.

        Core stores an input under the name of the branch it was set on, and a
        simulation reads its own branch's inputs before those of the branches
        it was made from. So for each variable and period with an input, both
        simulations must read the same branch's.
        """
        holding = {}
        for _, keys, *_ in adopted:
            for name, branch, period in keys:
                holding.setdefault((name, period), set()).add(branch)

        def branches_read(simulation):
            order = _visible_branch_names(simulation)
            return [
                next((branch for branch in order if branch in branches), None)
                for branches in holding.values()
            ]

        if branches_read(self) != branches_read(donor):
            raise ValueError(
                f"Cannot take the populations of branch {donor.branch_name!r} on "
                f"branch {self.branch_name!r}, which would not read the inputs "
                "set on it. Take them on a branch of the same name instead (see "
                "get_branch)."
            )

    def _donor_of(self, populations) -> Optional["Simulation"]:
        """The other simulation that made ``populations``, or None if this one
        made them or none has taken them yet. Refuses those that this
        simulation can't describe (see ``build_from_populations``)."""
        if getattr(self, WHOLE_POPULATION, None) is not None:
            raise ValueError(
                "Cannot replace the populations of a household subset: it reads "
                "some values from the households it was made from."
            )
        makers = {
            id(population.simulation): population.simulation
            for population in populations.values()
            if population.simulation is not None
        }
        if len(makers) > 1:
            raise ValueError(
                "Cannot take populations made by more than one simulation: each "
                "describes the people of its own."
            )
        donor = next(iter(makers.values()), None)
        if donor is None:
            return None
        current = getattr(donor, "populations", {})
        if any(
            population.simulation is donor and current.get(name) is not population
            for name, population in populations.items()
        ):
            raise ValueError(
                "Cannot take populations that the simulation which made them has "
                "since replaced: its dataset now describes other people. Take "
                "them before it is built again, or take its current ones."
            )
        if donor is self:
            return None
        if not isinstance(donor, Simulation):
            raise ValueError(
                "Cannot take the populations of a policyengine-core simulation: "
                "it does not record how its data were measured, as "
                "policyengine_uk.Simulation does. Build a policyengine_uk "
                "simulation from the same data, and take its populations."
            )
        if getattr(donor, WHOLE_POPULATION, None) is not None:
            raise ValueError(
                "Cannot take the populations of a household subset: its dataset "
                "also holds the households the subset leaves out. Build a "
                "simulation from a dataset of the households to keep, and take "
                "its populations."
            )
        return donor

    def _adopt_data_records(self, donor: "Simulation") -> None:
        """Describe the data behind the populations taken from ``donor``.

        Exports and the State Pension's data year read these.
        """
        self.built_from_dataset = donor.built_from_dataset
        self.start_instant = donor.start_instant
        self.has_axes = getattr(donor, "has_axes", False)
        self.dataset = _separate_copy(donor.dataset)
        self._isa_income_contracts = copy.deepcopy(
            getattr(donor, "_isa_income_contracts", {})
        )
        self._savings_income_projection = getattr(
            donor, "_savings_income_projection", None
        )
        if getattr(self, "input_variables", None) is not None:
            names = self._adopted_input_names(donor)
            # Those names that stand for supplied values (delete_arrays).
            self._adopted_names = frozenset(names)
            # Loading an export reads these whether or not the donor entered
            # them. Without an entry the export holds the model's default.
            self.input_variables = names + [
                name
                for name in NEEDED_TO_LOAD
                if name not in names and name in self.tax_benefit_system.variables
            ]
        # The marks of entries in fractions of a penny are one for each person
        # (utils.entered_fractions), so the replaced people's do not fit these.
        self._entered_fractions = {
            key: lost.copy()
            for key, lost in (donor.__dict__.get("_entered_fractions") or {}).items()
            if key in self._user_input_keys
        }
        # Warn about these people's State Pension split too, if it is ignored.
        self.__dict__.pop("_state_pension_split_ignored_warned", None)
        # Whether the dataset leaves out a State Pension split depends on this
        # simulation's rules, not the donor's.
        self._update_split_exports()

    def _adopted_input_names(self, donor: "Simulation") -> List[str]:
        """The names a single-year export writes as entered: those the donor's
        export names, without any that this simulation did not take, that its
        tax-benefit system does not have, or that the model alone gave a value
        (``set_model_value``), which would come back as a supplied one."""
        held = {
            name
            for population in self.populations.values()
            for name, holder in population._holders.items()
            if holder.get_known_periods()
        }
        model_values = getattr(self, "_model_values", None) or {}
        supplied = {
            key[0] for key in self._user_input_keys or () if key not in model_values
        }
        only_model = {name for name, *_ in model_values} - supplied
        variables = self.tax_benefit_system.variables
        names = getattr(donor, "input_variables", None)
        # A donor still being built has not listed its inputs yet.
        return [
            name
            for name in (variables if names is None else names)
            if name in held and name in variables and name not in only_model
        ]

    def set_input(self, variable_name: str, period: Period, value) -> None:
        # Flat situations, data frames and later edits bypass
        # preprocess_situation.
        if variable_name in RECLAIM_VARIABLES:
            check_reclaim_input(period)
        if variable_name in REGISTERED_DRAW_NAMES:
            # Before core stores anything: never during a calculation, and
            # never over a value calculated from an earlier state.
            check_new_draw_input(self, variable_name)
        elif variable_name == STUDENT_LOAN_TAKE_UP:
            # Before core stores the values: only booleans and 0 or 1.
            check_boolean_input(variable_name, value)
        # What is set here is supplied, even a value equal to the model's own,
        # so forget the model value (set_model_value) of each period the call
        # stores a value for, and only those. set_model_value records its
        # value as the model's after this call.
        records = model_value_input_records(self, variable_name)
        # This depth covers every calculate call, including nongains
        # variables. A formula can write to a new branch whose own depth is
        # zero while an ancestor is calculating. Core tracks formula reads,
        # but the pension split also depends on which inputs are stored.
        # Direct edits with every ancestor idle must refresh dependent values
        # before the next outermost calculation.
        calculation = self
        while calculation is not None and not getattr(
            calculation, "_cgt_calculation_depth", 0
        ):
            calculation = getattr(calculation, "parent_branch", None)
        external = (
            getattr(self, "input_variables", None) is not None and calculation is None
        )
        branch_input = calculation is not self and variable_name in SPLIT_CACHE_INPUTS
        refresh_split = calculation is not None and (
            variable_name in SPLIT_INPUTS
            or (
                (
                    branch_input
                    or variable_name in PENSION_COMPONENTS
                    or has_reformed_pension_type(self)
                )
                and self._has_split_input_to_refresh()
            )
        )
        stored = set()
        try:
            recording = (
                self._record_stored_inputs()
                if external or refresh_split
                else nullcontext(stored)
            )
            # _record_input marks each slot this stores.
            self._entry_lost_fractions = lost_fractions(value)
            with recording as stored:
                super().set_input(variable_name, period, value)
        finally:
            self._entry_lost_fractions = None
            forget_replaced_model_values(self, variable_name, records)
            if stored and refresh_split:
                # The split inspects stores without calling their formulas.
                # Core cannot see those dependencies. Clear calculated
                # consumers too, before another read or clone in this formula.
                self._refresh_calculated_values()
            elif stored:
                self._external_input_change_pending = True
        # Inputs do not carry back, so give the simulation its identifiers
        # for the year the input starts in if it holds them only for later
        # years. See ``policyengine_uk.data.input_dataframe.hold_identifiers_in``.
        hold_identifiers_in(self, variable_name, period)

    def clone(self, *args, **kwargs) -> "Simulation":
        self._install_switched_on_reforms()
        clone = super().clone(*args, **kwargs)
        clone._construction_reform_state = copy.deepcopy(
            getattr(self, "_construction_reform_state", None)
        )
        clone._variables_before_modifier = None
        clone._definitions_before_modifier = None
        copy_model_values(self, clone)
        clone._filling_unrelated_rows = set()
        clone.__dict__.pop("_state_pension_split_ignored_warned", None)
        # The branches this simulation's formulas share stay its own.
        clone.__dict__.pop(SHARED_CALCULATIONS, None)
        clone._cgt_input_provenance = copy.deepcopy(
            getattr(self, "_cgt_input_provenance", {})
        )
        clone._cgt_calculation_provenance = copy.deepcopy(
            getattr(self, "_cgt_calculation_provenance", {})
        )
        clone._cgt_default_cutoffs = getattr(self, "_cgt_default_cutoffs", {}).copy()
        clone._cgt_calculation_depth = 0
        clone._cgt_operation_inputs = set()
        clone._cgt_defaulted_periods = set(getattr(self, "_cgt_defaulted_periods", ()))
        clone._isa_income_contracts = copy.deepcopy(
            getattr(self, "_isa_income_contracts", {})
        )
        clone._savings_income_projection = getattr(
            self, "_savings_income_projection", None
        )
        return clone

    def _isa_latest_input(self, name, period, *, earlier=False):
        return latest_input(self, name, period, earlier=earlier)

    def has_isa_interest_detail_input(self, period) -> bool:
        """Whether this branch supplies an applicable ISA cash-interest detail.

        Computed caches are excluded, as in Core's carry-over input rule. A
        future detail cannot change an earlier year's aggregate.
        """
        return has_isa_interest_detail_input(self, period)

    def _isa_stored_exemption(self, period):
        # Core can store a rolling year or a longer YEAR input as given. The
        # latter carries its whole amount into a queried year; it is not a
        # sum of calendar-year flows. Use the same first definition-year
        # anchor when translating that stored amount in either direction.
        return self.calculate(TAX_FREE_INTEREST, period_(period).start.period("year"))

    def _record_derived(self, variable_name):
        # The value depends on which other periods hold inputs, as an uprated
        # one does in Core, so an input set for any period can change it.
        self._get_store_history().record_derived(variable_name, next_sequence_number())

    def _index_growth(self, index_name, source, period):
        # Core's uprating factor: the ratio of the index at the two starts,
        # or 1 where the index has no value or is zero at the source.
        if index_name is None:
            return 1
        index = self.tax_benefit_system.parameters.get_child(index_name)
        source_index = _uprating_index_value(index, source.start)
        target_index = _uprating_index_value(index, period.start)
        return (
            target_index / source_index
            if source_index not in (None, 0) and target_index is not None
            else 1
        )

    def _latest_source(self, name, period):
        source = self._isa_latest_input(name, period, earlier=True)
        if source is None:
            # Core first uprates strictly earlier annual inputs, then carries
            # an input starting on the query date if there was none earlier.
            source = self._isa_latest_input(name, period)
        return source

    def _abolished(self, name, period) -> bool:
        # Core's own test for gov.abolitions, which a reform may supply and
        # the baseline does not: without the node, nothing is abolished.
        try:
            return bool(self.tax_benefit_system.parameters(period).gov.abolitions[name])
        except Exception:
            return False

    def _carries_over(self, variable) -> bool:
        # Core's own test for carrying over an input with no index.
        return (
            self.tax_benefit_system.auto_carry_over_input_variables
            and variable.calculate_output is None
        )

    def _stands_for_stored_parts(self, variable, period) -> bool:
        # A stored total means the sum of the parts STORED_HOUSEHOLD_TOTALS
        # names for it, each a plain input. Grow it only while the variable
        # still sums exactly those parts, each once, with nothing subtracted,
        # and each part still reads its inputs: the total's own period, a
        # float Core doesn't round, no computation prerequisite, no formula,
        # sum or subtraction for this period, no defined_for mask, not
        # neutralized or abolished, and an index or Core's carry-over to bring
        # an earlier input forward. Anything a reform changes there leaves the
        # total to Core, as in data with no stored total.
        parts = STORED_HOUSEHOLD_TOTALS.get(variable.name)
        if (
            parts is None
            or not built_from_data(self)
            or variable.get_formula(period) is not None
            or variable.subtracts
            or sorted(variable.adds or ()) != sorted(parts)
        ):
            return False
        for name in parts:
            part = self.tax_benefit_system.variables.get(name)
            if (
                part is None
                or part.definition_period != variable.definition_period
                or part.value_type is not float
                or part.requires_computation_after
                or part.get_formula(period) is not None
                or part.adds
                or part.subtracts
                or part.defined_for is not None
                or part.is_neutralized
                or self._abolished(name, period)
                or not (part.uprating is not None or self._carries_over(part))
            ):
                return False
        return True

    def _stored_household_total(self, variable, period):
        # A dataset that stores a household total keeps it, projected like
        # its parts, in every year (#2740). Core serves the stored total for
        # each year the data hold. For a later year it runs the variable's
        # sum of person balances, which such data need not hold, so grow the
        # latest stored total instead, as Core grows an input with `uprating`.
        # Which years hold the total or its parts decides the result.
        if not self._stands_for_stored_parts(variable, period):
            return None
        self._record_derived(variable.name)
        source = self._latest_source(variable.name, period)
        if source is None:
            return None
        for part in variable.adds:
            part_source = self._isa_latest_input(part, period)
            if part_source is None:
                continue
            native = self.tax_benefit_system.variables[part].definition_period
            if part_source.start > source.start or part_source.unit != native:
                # Person balances stored for a later year than the total give
                # the newer observation, and Core doesn't uprate a balance
                # stored in another unit, so their sum stands.
                return None
        try:
            index_name = stored_total_uprating(self.tax_benefit_system, variable.name)
        except ValueError:
            # Parts that grow by different indices give the total no index of
            # its own, so their sum stands.
            return None
        # The grown total reads none of the parts, so record them: a part
        # input that a branch sets later for a later year then replaces it.
        for part in variable.adds:
            self._record_derived(part)
        stored = self.get_holder(variable.name).get_array(source, self.branch_name)
        return stored * self._index_growth(index_name, source, period)

    def _is_one_year_input(self, variable, period) -> bool:
        # Preserve existing UC awards in these two years until the model
        # can determine the minimum income floor by assessment period. A
        # start-up period running on 13 March 2020 kept its remaining months for
        # after the floor returned in August 2021 (SI 2021/807 reg 2(2)(b)).
        if variable.name in {
            "uc_is_in_pregnancy_or_post_confinement_period",
            "uc_is_in_startup_period",
        } and period.start.year in (2020, 2021):
            return False
        # A year-specific input that no formula decides in this period: neither
        # its own nor one a reform gives it. Those that data report too are
        # year-specific only in a household situation.
        return (
            (
                variable.name in YEAR_SPECIFIC_INPUTS
                or (
                    variable.name in HOUSEHOLD_YEAR_SPECIFIC_INPUTS
                    and not built_from_data(self)
                )
            )
            and variable.definition_period == "year"
            and variable.get_formula(period) is None
            and not variable.adds
            and not variable.subtracts
        )

    def _one_year_input(self, variable, period):
        # The input entered for this period's year, or the default once an
        # earlier one has ended. With none entered by this year, None leaves the
        # default to Core, which doesn't cache it: a cached one would be
        # exported, and read back as an entry. An input belongs to the year it
        # starts in, so one entered by months doesn't reach the next. One
        # entered for several years belongs to each. Where two cover the year,
        # the one that starts last applies. An entry for exactly the year comes
        # first: Core reads it without asking here (_join_one_year_rows).
        holder = self.get_holder(variable.name)
        year = period.start.year
        entered = [
            source
            for source in holder.get_input_periods(self.branch_name)
            if source.start.year <= year
            and holder.get_array(source, self.branch_name) is not None
        ]
        if not entered:
            return None
        self._record_derived(variable.name)

        def covers(source):
            if source.unit == "eternity":
                return True
            years = source.size if source.unit == "year" else source.size / 12
            return year < source.start.year + years

        sources = [source for source in entered if covers(source)]
        if not sources:
            return holder.default_array()
        source = max(sources, key=lambda source: (source.start, source.stop))
        return holder.get_array(source, self.branch_name)

    def _uk_total_without_weights(self, variable, period):
        # A UK total's own index grows it with population, as Core grows the
        # household weights. Data with no weights count each household as one
        # in every year, so there the total grows like the column it sums. A
        # situation's household is not the whole UK: its total grows with the
        # UK's population, whether or not the household has a weight. A reform's
        # own variable can share the prefix and keeps its own index.
        if not built_from_data(self) or variable.name not in uk_total_columns():
            return None
        # Weights set later for this year or an earlier one change the result.
        self._record_derived("household_weight")
        if self._latest_source("household_weight", period) is not None:
            return None
        self._record_derived(variable.name)
        source = self._latest_source(variable.name, period)
        if source is None:
            return None
        column = self.tax_benefit_system.variables[
            variable.name.removeprefix(UK_TOTAL_PREFIX)
        ]
        stored = self.get_holder(variable.name).get_array(source, self.branch_name)
        return stored * self._index_growth(column.uprating, source, period)

    def _run_formula(self, variable, population, period):
        if self._is_one_year_input(variable, period):
            entered = self._one_year_input(variable, period)
            if entered is not None:
                return entered
        if variable.name in STORED_HOUSEHOLD_TOTALS:
            stored = self._stored_household_total(variable, period)
            if stored is not None:
                return stored
        if getattr(self, "_has_unrelated_omissions", False):
            answers, token = start_run(
                self, answers_when_filling(self, variable.name, period)
            )
            try:
                result = super()._run_formula(variable, population, period)
            except (CycleError, SpiralError):
                raise
            except Exception:
                # This run read several households' entries together. If no
                # household has that combination, its error is nobody's, and
                # each one is worked out with its own entries below.
                needed = households_being_filled(self, variable.name, period)
                if households_told_so(self, answers, needed).any():
                    raise
                result = None
            finally:
                finish_run(token)
            if answers.asked:
                run = super()._run_formula
                result = separate_households(
                    self,
                    variable,
                    period,
                    result,
                    answers,
                    lambda: run(variable, population, period),
                    households_being_filled(self, variable.name, period),
                )
        else:
            result = super()._run_formula(variable, population, period)
        if result is None and variable.name.startswith(UK_TOTAL_PREFIX):
            return self._uk_total_without_weights(variable, period)
        if result is None and getattr(self, "_has_unrelated_omissions", False):
            result = carried_apart(self, variable, period)
        if (
            result is not None
            or variable.name != SAVINGS_INTEREST
            or period.unit != "year"
            or simulation_contract(self, period.start.year)["projection"]
            != "legacy_gross"
        ):
            return result

        # This is fallback, after Core's explicit input/abolition checks and
        # policy formulas. Preserve the old gross history even past the last
        # materialized dataset year; new additive records use Core normally.
        self._record_derived(variable.name)
        source = self._latest_source(variable.name, period)
        holder = self.get_holder(variable.name)
        if source is None:
            gross = holder.default_array()
        else:
            gross = holder.get_array(source, self.branch_name)
            if (
                simulation_contract(self, source.start.year)["representation"]
                == "additive"
            ):
                gross = gross + self._isa_stored_exemption(source)
            gross = gross * self._index_growth(variable.uprating, source, period)
        return gross - self.calculate(TAX_FREE_INTEREST, period)

    @staticmethod
    def _cgt_supplied_record() -> dict:
        return {
            "status": "supplied",
            "method": "supplied_input",
            "source_period": None,
            "projection_fingerprint": None,
        }

    def _record_input(
        self, variable: str, branch: str, period: Period, origin: Optional[dict]
    ) -> None:
        forget_omission(self.get_holder(variable), branch, period)
        forget_shared_calculations(self)
        mark_entry(
            self,
            variable,
            branch,
            period,
            self.__dict__.get("_entry_lost_fractions"),
        )
        if variable in (
            FLAT_SHARE,
            ADDON_WEEKLY_BASE,
            "benunit_rent",
            "is_claimant_or_partner",
            "pip_m_category",
            "adp_mobility_category",
            "is_in_full_time_education",
            "maintenance_loan_sponsor_income",
            *COUPLE_INPUTS,
        ):
            # An accepted array write supplies every row, even for an
            # unchanged zero. Clones share the old mapping until a write.
            holder = self.get_holder(variable)
            omissions = getattr(holder, "_split_omissions", None)
            if omissions and (branch, period) in omissions:
                holder._split_omissions = omissions.copy()
                del holder._split_omissions[branch, period]
            return
        if variable not in CGT_DATASET_INPUTS:
            return
        holder = self.get_holder(variable)
        # Core logs the canonical key after storing the array. A write can
        # only go to disk when this exact slot has no memory value.
        tier = "memory" if holder._memory_storage.has(period, branch) else "disk"
        records = self._cgt_input_provenance.setdefault(variable, {})
        records[branch, period, tier] = _CgtOrigin(
            self._cgt_supplied_record() if origin is None else origin
        )
        calculations = self._cgt_calculation_provenance.get(variable, {})
        calculations.pop((branch, period, tier), None)
        calculations.pop((branch, period, None), None)
        self._mark_cgt_defaults_retired(variable, branch, period)

    def _mark_cgt_defaults_retired(
        self, variable: str, branch: str, period: Period
    ) -> None:
        if not self._cgt_calculation_provenance.get(variable):
            return
        # Each write retires completed defaults at or after its start.
        # Keep the earliest outstanding start for each affected branch.
        visible = self._get_visible_branch_names()
        for slot in visible if branch in visible else (branch,):
            key = variable, slot
            cutoff = self._cgt_default_cutoffs.get(key, period.start)
            self._cgt_default_cutoffs[key] = min(cutoff, period.start)

    def _cgt_default_retired(self, variable: str, branch: str, period: Period) -> bool:
        cutoff = self._cgt_default_cutoffs.get((variable, branch))
        return cutoff is not None and cutoff <= period.start

    def _retire_cgt_defaults(self, variable: str, branch: str) -> None:
        # Apply the pending cutoff before adding a new completed default.
        cutoff = self._cgt_default_cutoffs.pop((variable, branch), None)
        if cutoff is None:
            return
        records = self._cgt_calculation_provenance.get(variable, {})
        for (slot, period, tier), origin in list(records.items()):
            if (
                slot == branch
                and origin.definition is not None
                and cutoff <= period.start
            ):
                del records[slot, period, tier]

    def _capture_cgt_supplied_inputs(self, donor=None) -> None:
        # Population adoption installs input keys without writing the values again.
        origins = getattr(donor, "_cgt_input_provenance", {})
        for variable, branch, period in getattr(self, "_user_input_keys", ()) or ():
            if variable not in CGT_DATASET_INPUTS:
                continue
            holder = self.get_holder(variable)
            records = self._cgt_input_provenance.setdefault(variable, {})
            for tier in ("memory", "disk"):
                key = branch, period, tier
                if key not in records and holder._stores_user_input(
                    period, branch, tier
                ):
                    # Preserve projected origins only for slots we actually took.
                    origin = origins.get(variable, {}).get(key)
                    records[key] = (
                        copy.deepcopy(origin)
                        if origin is not None
                        else _CgtOrigin(self._cgt_supplied_record())
                    )

    def _cgt_visible_slot(
        self, holder, period: Period
    ) -> tuple[Optional[str], Optional[str]]:
        for branch in holder._readable_branches(self.branch_name):
            if holder._memory_storage.has(period, branch):
                return branch, "memory"
            disk = holder._disk_storage
            if disk is not None and disk.has(period, branch):
                return branch, "disk"
        return None, None

    @staticmethod
    def _cgt_slot_sequence(
        holder, period: Period, branch: str, tier: Optional[str]
    ) -> Optional[int]:
        # An unnumbered array in memory can hide a numbered one on disk.
        if tier == "memory":
            return holder._memory_storage._sequence_numbers.get(f"{branch}:{period}")
        if tier == "disk":
            return holder._disk_storage._sequence_numbers.get(f"{branch}_{period}")
        return None

    def _cgt_present_provenance(self) -> dict:
        if not hasattr(self, "populations"):
            return {}
        records = {}
        variables = dict.fromkeys(
            (*self._cgt_input_provenance, *self._cgt_calculation_provenance)
        )
        for variable in variables:
            holder = self.get_holder(variable)
            inputs = self._cgt_input_provenance.get(variable, {})
            calculations = self._cgt_calculation_provenance.get(variable, {})
            for period in dict.fromkeys(
                period for origins in (inputs, calculations) for _, period, _ in origins
            ):
                branch, tier = self._cgt_visible_slot(holder, period)
                origin = self._cgt_visible_record(holder, period, branch, tier)
                if origin is not None:
                    records.setdefault(variable, {})[str(period)] = origin
        # Neutralisation returns a default before Core reads or caches arrays.
        # Keep the loaded origin separately so undoing it cannot erase history.
        for variable, period in self._cgt_defaulted_periods:
            if self._cgt_is_neutralized(variable, period_(period)):
                records.setdefault(variable, {})[period] = self._cgt_default_record()
        return records

    def _cgt_visible_record(
        self, holder, period: Period, branch: Optional[str], tier: Optional[str]
    ) -> Optional[dict]:
        if branch is not None:
            return self._cgt_slot_record(holder, period, branch, tier)
        # A completed fallback can stand without an array.
        for visible in self._get_visible_branch_names():
            record = self._cgt_slot_record(holder, period, visible, None)
            if record is not None:
                return record
        return None

    def _cgt_slot_record(
        self, holder, period: Period, branch: str, tier: Optional[str]
    ) -> Optional[dict]:
        variable = holder.variable.name
        key = branch, period, tier
        records = self._cgt_input_provenance.get(variable, {})
        calculations = self._cgt_calculation_provenance.get(variable, {})
        if tier is None:
            # No array survives in this branch and period.
            for missing in ("memory", "disk"):
                records.pop((branch, period, missing), None)
                calculations.pop((branch, period, missing), None)
        else:
            calculations.pop((branch, period, None), None)
        origin = calculations.get(key)
        if origin is not None:
            if self._cgt_calculation_stands(holder, period, branch, tier, origin):
                return origin.record
            del calculations[key]
        origin = records.get(key)
        if origin is not None:
            if self._cgt_is_stored_input(holder, period, branch, tier):
                return origin.record
            del records[key]
        return None

    def _cgt_calculation_stands(
        self,
        holder,
        period: Period,
        branch: str,
        tier: Optional[str],
        origin: _CgtOrigin,
    ) -> bool:
        """Whether the completed calculation still describes its slot."""
        if origin.definition is not None and (
            self._cgt_default_retired(holder.variable.name, branch, period)
            or calculation_definition(
                self.tax_benefit_system.get_variable(holder.variable.name), period
            )
            != origin.definition
            or any(p.start <= period.start for p in holder.get_input_periods(branch))
        ):
            return False
        if origin.sequence is not None:
            return (
                self._cgt_slot_sequence(holder, period, branch, tier) == origin.sequence
            )
        return origin.definition is not None and tier is None

    def _cgt_is_stored_input(
        self, holder, period: Period, branch: str, tier: str
    ) -> bool:
        keys = getattr(self, "_user_input_keys", None) or ()
        return (
            holder.variable.name,
            branch,
            period,
        ) in keys and holder._stores_user_input(period, branch, tier)

    def _cgt_supplied_tier(self, holder, period: Period, branch: str) -> Optional[str]:
        # Replay and subsampling prefer a genuine memory input, then a disk
        # input even if a cache in memory hides it.
        for tier in ("memory", "disk"):
            if self._cgt_is_stored_input(holder, period, branch, tier):
                return tier
        return None

    def _forget_cgt_default_records(
        self, variables: Iterable[str] = None, period: Period = None
    ) -> None:
        """Retire completed defaults where calculated values are dropped.

        Limit the drop to the specified variables and contained periods when
        given. An origin attached to a stored input follows that input.
        """
        names = None if variables is None else set(variables)
        deleted_period = None if period is None else period_(period)
        for variable, records in getattr(
            self, "_cgt_calculation_provenance", {}
        ).items():
            if names is not None and variable not in names:
                continue
            for (branch, recorded_period, tier), origin in list(records.items()):
                if origin.definition is not None and (
                    deleted_period is None or deleted_period.contains(recorded_period)
                ):
                    del records[branch, recorded_period, tier]

    @staticmethod
    def _cgt_default_record() -> dict:
        return {
            "status": "default",
            "method": "default",
            "source_period": None,
            "projection_fingerprint": None,
        }

    @staticmethod
    def _cgt_unknown_record() -> dict:
        return {
            "status": "unknown",
            "method": "model_calculation",
            "source_period": None,
            "projection_fingerprint": None,
        }

    def _cgt_is_neutralized(self, variable_name: str, period: Period) -> bool:
        variable = self.tax_benefit_system.get_variable(variable_name)
        if variable.is_neutralized:
            return True
        try:
            return bool(
                self.tax_benefit_system.parameters(period).gov.abolitions[variable_name]
            )
        except (AttributeError, KeyError):
            return False

    def _cgt_projected_record(self, method: str, source_period) -> dict:
        projection = self.tax_benefit_system.parameters.get_child(
            CGT_INDEX_PATH
        ).metadata["projection"]
        return {
            "status": "projected",
            "method": method,
            "source_period": str(source_period),
            "projection_fingerprint": projection.get("fingerprint"),
            "projection_name": projection["name"],
        }

    def _extend_dataset_with_cgt_provenance(self, dataset):
        """Retain the origin of inputs materialised by this loader only."""
        source_year = int(dataset.time_period)
        variables = [v for v in CGT_DATASET_INPUTS if v in dataset.person.columns]
        extended = extend_single_year_dataset(
            dataset, self.tax_benefit_system.parameters
        )
        # This private, in-memory annotation travels with the URL-cache value.
        # External multi-year files have no certified projection history.
        extended._cgt_extension_provenance = {
            variable: {
                str(year): self._cgt_projected_record("dataset_extension", year - 1)
                for year in extended.years
                if year > source_year
            }
            for variable in variables
        }
        return extended

    def _restore_cgt_extension_provenance(self, dataset) -> None:
        for variable, records in getattr(
            dataset, "_cgt_extension_provenance", {}
        ).items():
            for period, origin in records.items():
                if self.disable_economic_assumptions:
                    # The loader reset this amount to its base-year value.
                    origin = self._cgt_unknown_record()
                self._label_cgt_input(variable, period_(period), origin.copy())

    def _label_cgt_input(self, variable: str, period: Period, origin: dict) -> None:
        """Attach a known origin to the input loaded in this simulation."""
        holder = self.get_holder(variable)
        period = holder._storage_period(period)
        branch = self.branch_name
        tier = self._cgt_supplied_tier(holder, period, branch)
        if tier is not None:
            records = self._cgt_input_provenance.setdefault(variable, {})
            records[branch, period, tier] = _CgtOrigin(origin)

    def _cgt_calculation_record(
        self, variable_name: str, period: Period, neutralized: bool = False
    ) -> dict:
        """Describe ordinary annual input uprating without inferring external history."""
        if neutralized:
            return self._cgt_default_record()
        holder = self.get_holder(variable_name)
        storage_period = holder._storage_period(period)
        branch, tier = self._cgt_visible_slot(holder, storage_period)
        record = self._cgt_visible_record(holder, storage_period, branch, tier)
        if record is not None:
            return record
        unknown = self._cgt_unknown_record()
        if branch is not None:
            # A cache write without an origin may predate the current inputs.
            return (
                self._cgt_supplied_record()
                if self._cgt_is_stored_input(holder, storage_period, branch, tier)
                else unknown
            )
        variable = holder.variable
        if (
            period.unit != "year"
            or period.size != 1
            or variable.definition_period != period.unit
            or variable.defined_for is not None
            or variable.get_formula(period.start) is not None
            or variable.uprating != CGT_INDEX_PATH
        ):
            return unknown
        inputs = holder.get_input_periods(self.branch_name)
        earlier = [p for p in inputs if p.unit == "year" and p.start < period.start]
        if earlier and not variable.is_neutralized:
            # Core breaks same-start ties by period end. Avoid certifying the
            # less common multi-year input route as ordinary annual uprating.
            source = max(earlier, key=lambda p: (p.start, p.stop))
            if source.size != 1:
                return unknown
            return self._cgt_projected_record("input_uprating", source)
        if inputs and not variable.is_neutralized:
            # Non-annual carry-over, or another route outside this contract.
            if any(p.start <= period.start for p in inputs):
                return unknown
        return self._cgt_default_record()

    def _record_cgt_calculation(
        self, variable: str, period: Period, record: dict
    ) -> None:
        holder = self.get_holder(variable)
        storage_period = holder._storage_period(period)
        branch, tier = self._cgt_visible_slot(holder, storage_period)
        # A nested calculation or an accepted write can already own the slot.
        if self._cgt_visible_record(holder, storage_period, branch, tier) is not None:
            return
        definition = None
        sequence = None
        if branch is not None and self._cgt_is_stored_input(
            holder, storage_period, branch, tier
        ):
            records = self._cgt_input_provenance.setdefault(variable, {})
            records[branch, storage_period, tier] = _CgtOrigin(
                self._cgt_supplied_record()
            )
            return
        if record["status"] == "default":
            definition = calculation_definition(holder.variable, storage_period)
        if branch is not None:
            sequence = self._cgt_slot_sequence(holder, storage_period, branch, tier)
            if sequence is None:
                return
        elif definition is None:
            return
        slot = branch or self.branch_name
        if definition is not None:
            self._retire_cgt_defaults(variable, slot)
        records = self._cgt_calculation_provenance.setdefault(variable, {})
        records[slot, storage_period, tier] = _CgtOrigin(record, sequence, definition)

    def _warn_unused_cgt_projection(self, period: Period) -> None:
        projection = self.tax_benefit_system.capital_gains_projection
        if (
            not self._cgt_warning_enabled
            or self._cgt_warned_unused
            or self.branch_name != "default"
            or projection is None
            or period.start.year <= projection.base_year
        ):
            return
        records = self._cgt_present_provenance()
        covered = {
            variable: records.get(variable, {}).get(str(period))
            for variable in CGT_INPUTS
        }
        # Populations taken from another simulation can hold amounts projected
        # by its projection, which are supplied to this one.
        if any(
            record
            and record["status"] == "projected"
            and record["projection_name"] == projection.name
            for record in covered.values()
        ):
            return
        supplied = [
            variable
            for variable, record in covered.items()
            if record
            and record["status"] in ("supplied", "projected")
            and (variable, str(period)) in self._cgt_operation_inputs
        ]
        if supplied:
            self._cgt_warned_unused = True
            warnings.warn(
                f"Capital gains projection {projection.name!r} was not applied to "
                f"the supplied CGT inputs for {period}: {', '.join(supplied)}. "
                "Their values remain authoritative; their historical projection "
                "is unknown unless recorded. Inspect "
                "capital_gains_projection_metadata['application'] for loaded and "
                "calculated coverage.",
                UnusedCapitalGainsProjectionWarning,
                stacklevel=3,
            )

    @property
    def capital_gains_projection_metadata(self) -> dict:
        """Projection and runtime provenance for output metadata/cache fingerprints.

        Callers must additionally record dataset identity and the policy scenario.
        Pre-materialised annual inputs remain authoritative over these assumptions.
        """
        parameter = self.tax_benefit_system.parameters.get_child(CGT_INDEX_PATH)
        return {
            **copy.deepcopy(parameter.metadata["projection"]),
            "policyengine_uk_version": version("policyengine-uk"),
            "policyengine_core_version": version("policyengine-core"),
            "configuration_scope": "configured_assumptions",
            "application": capital_gains_application_metadata(
                self._cgt_present_provenance()
            ),
        }

    def _dataset_cache_key(self, source: str):
        """The URL dataset cache key for a source, or None not to cache.

        A cached dataset is already projected to later years, so it is shared
        only between simulations that project it identically: none with a
        scenario applied before data load (whose modifier can change how the
        data is read, as a structural reform re-ordering an enum does), and
        only those whose uprating inputs are current law's. A simulation with
        changed inputs (a macro scenario, ``no_economic_assumptions``, or a
        reform that changes them) neither reads nor writes the cache.
        """
        if self._scenario_before_data_load:
            return None
        system = self.tax_benefit_system
        if uprating_input_fingerprint(
            system.parameters
        ) != _current_law_uprating_fingerprint(system.capital_gains_projection):
            return None
        if system.capital_gains_projection is None:
            return source
        metadata = self.capital_gains_projection_metadata
        return (
            source,
            metadata["fingerprint"],
            metadata["policyengine_uk_version"],
            metadata["policyengine_core_version"],
        )

    def reset_calculations(self):
        retained = retained_input_variables(self)
        decisions = self.__dict__.pop("_state_pension_split_decisions", None)
        # The pension split's explicit reset keeps raw non-derived overrides
        # as well as recorded inputs. They are still raw cache entries and
        # must not be promoted to supplied inputs for export or reform replay.
        split_names = (
            SPLIT_CACHE_INPUTS & self.tax_benefit_system.variables.keys()
            if decisions or self._has_split_input_to_refresh()
            else set()
        )
        for variable in self.tax_benefit_system.variables:
            if variable not in retained and variable not in split_names:
                self.delete_arrays(variable)
        drop_calculated_years(
            self,
            retained.intersection(self.tax_benefit_system.variables) | split_names,
            keep_overrides=split_names,
        )
        self._refresh_store_history()
        self._external_input_change_pending = False

    def get_known_variables(self):
        variables = []
        for variable in self.tax_benefit_system.variables:
            if len(self.get_holder(variable).get_known_periods()) > 0:
                variables.append(variable)
        return variables

    def apply_parameter_changes(self, changes: dict):
        """Rebuild the parameters with ``Scenario.parameter_changes``.

        Each change is written onto the statutory timeline (see
        ``policyengine_uk.utils.dated_reforms`` for how its period keys are
        read) and the parameters are processed as current law is.
        """
        self.apply_parameter_assignments(
            read_parameter_changes(
                _canonical_parameter_paths(changes),
                calendar_years=parameter_reads_calendar_years(),
            )
        )

    def apply_scenario_parameters(self, scenario: Scenario) -> None:
        """Rebuild the parameters with a scenario's parameter changes.

        Takes ``parameter_changes`` and then each of the scenario's
        ``dated_reforms`` in order, in one rebuild. Changes a dated reform
        leaves to the annualised parameters (single-day keys and paths the
        statutory tree does not define) are applied by the scenario's
        modifier instead.
        """
        self.apply_parameter_assignments(_scenario_assignments(scenario))

    def _scenario_changes_uprating_inputs(self, scenario: Scenario) -> bool:
        """Whether a scenario's parameter changes change the dataset uprating.

        Compares the uprating fingerprint of the parameters with the changes
        (rebuilt on a copy of the system, a rebuild the memo then serves to
        this one) with that of the parameters without them.
        """
        assignments = _scenario_assignments(scenario)
        if not assignments:
            return False
        system = self.tax_benefit_system
        return uprating_input_fingerprint(
            system.parameters_with(assignments)
        ) != uprating_input_fingerprint(system.parameters)

    def apply_parameter_assignments(self, assignments: list) -> None:
        """Rebuild the parameters with changes on the statutory timeline."""
        if not assignments:
            return
        self.tax_benefit_system.apply_parameter_assignments(assignments)
        if getattr(self, "populations", None) is not None:
            # Building from a situation or dataset can calculate values;
            # recompute them under the rebuilt parameters.
            self._invalidate_all_caches()
            self._update_split_exports()

    def _join_one_year_rows(self, builder):
        # Core fills omitted rows with defaults. Resolve overlapping periods
        # while the builder still distinguishes those rows from explicit zeros.
        # An exact annual input bypasses _run_formula, so join it here too.
        for name in ONE_YEAR_FACTS.intersection(builder.input_rows):
            holder = self.get_holder(name)
            variable = holder.variable
            rows = builder.input_rows[name]
            if variable.definition_period != YEAR or len(rows) < 2:
                continue
            stride = builder.entity_counts[variable.entity.plural]
            positions = np.arange(holder.population.count) % stride
            by_year = {}
            for key, (_, given) in rows.items():
                source = period_(key)
                if source.unit == "day" or (
                    source.unit == "month" and source.size < 12
                ):
                    source = source.start.period(YEAR)
                array = holder.get_array(source, self.branch_name)
                if array is None:
                    continue
                mask = np.isin(positions, list(given))
                years = source.size if source.unit == YEAR else source.size // 12
                for year in range(source.start.year, source.start.year + years):
                    by_year.setdefault(year, []).append((source, mask, array))
            for year, entries in by_year.items():
                annual = period_(year)
                if len(entries) < 2 or not self._is_one_year_input(variable, annual):
                    continue
                result = holder.default_array()
                # Core prefers an exact match, then the latest starting input.
                for source, mask, array in sorted(
                    entries,
                    key=lambda item: (item[0] == annual, item[0].start, item[0].stop),
                ):
                    result[mask] = array[mask]
                holder.set_input(annual, result, self.branch_name)

    def build_from_situation(self, situation: Dict) -> None:
        """Build simulation from a situation dictionary.

        Args:
            situation: Dictionary describing household composition and characteristics
        """
        self._start_new_population(built_from_dataset=False)
        self.build_from_populations(self.tax_benefit_system.instantiate_entities())
        # Import here to avoid circular dependency
        from policyengine_core.simulations.simulation_builder import (
            SimulationBuilder,
        )
        from policyengine_uk.utils.situation_builder import with_everyone_in_a_group

        builder = SimulationBuilder()
        situation = with_everyone_in_a_group(
            self.tax_benefit_system, situation, builder
        )
        builder.default_period = self.default_input_period
        builder.build_from_dict(self.tax_benefit_system, situation, self)
        self._join_one_year_rows(builder)
        record_split_omissions(
            self.persons,
            situation,
            builder,
            extra_names=(
                "is_claimant_or_partner",
                "is_in_full_time_education",
                "pip_m_category",
                "adp_mobility_category",
            ),
        )
        record_entered_fractions(self, situation, builder)
        join_couple_entries(self)
        self.has_axes = builder.has_axes
        self._capture_cgt_supplied_inputs()

        self.dataset = UKSingleYearDataset.from_simulation(
            self, fiscal_year=self.default_input_period, _for_rebuild=True
        )
        # The snapshot calculates each supplied input variable at the default
        # input year. A capital gains input supplied only for later years
        # defaults there, a value core never stored (a later year holds the
        # input), so its record was never shown; the caller calculated nothing.
        self._forget_cgt_default_records(period=self.default_input_period)
        # Last, so that building the simulation calculates none of the values
        # an input was not given for.
        record_unrelated_omissions(self, builder)
        self.dataset._unrelated_omissions = omissions_by_id(
            self, self.default_input_period
        )

    def build_from_dataset_source(
        self, dataset_source: Union[str, os.PathLike]
    ) -> None:
        """Build simulation from a supported dataset source string."""
        dataset_source = os.fspath(dataset_source)
        if dataset_source.startswith("hf://"):
            self.build_from_url(dataset_source)
            return
        if dataset_source.startswith("gs://"):
            cache_key = self._dataset_cache_key(dataset_source)
            if cache_key is not None and cache_key in _url_dataset_cache:
                multi_year_dataset = _url_dataset_cache[cache_key]
                self.dataset = multi_year_dataset
                self.build_from_multi_year_dataset(multi_year_dataset)
                self._restore_cgt_extension_provenance(multi_year_dataset)
                return
            dataset_file = materialize_gcs_dataset_url(dataset_source)
            self.build_from_file(dataset_file, cache_key=dataset_source)
            return
        if "://" in dataset_source:
            raise ValueError(
                "Only HuggingFace, Google Cloud Storage, and local dataset "
                "sources are supported by policyengine-uk."
            )
        self.build_from_file(dataset_source)

    def build_from_file(
        self,
        dataset_file: Union[str, os.PathLike],
        *,
        cache_key: Optional[str] = None,
    ) -> None:
        """Build simulation from a local dataset file path."""
        dataset_file = os.fspath(dataset_file)

        if UKMultiYearDataset.validate_file_path(dataset_file, False):
            multi_year_dataset = UKMultiYearDataset(dataset_file)
        elif UKSingleYearDataset.validate_file_path(dataset_file, False):
            multi_year_dataset = self._extend_dataset_with_cgt_provenance(
                UKSingleYearDataset(dataset_file)
            )
        else:
            dataset = Dataset.from_file(dataset_file, self.default_input_period)
            self.build_from_dataset(dataset)
            return

        # Convert a detached source once, then cache only the canonical object.
        # Callers holding an old gross dataset retain their original values.
        multi_year_dataset = normalized_dataset(multi_year_dataset)
        # Pre-encode string enum columns to int16 once before caching so
        # subsequent loads skip the expensive astype(str) + searchsorted path.
        _pre_encode_enum_columns(multi_year_dataset, self.tax_benefit_system)
        key = self._dataset_cache_key(cache_key) if cache_key is not None else None
        if key is not None:
            _url_dataset_cache[key] = multi_year_dataset

        self.dataset = multi_year_dataset
        self.build_from_multi_year_dataset(multi_year_dataset)
        self._restore_cgt_extension_provenance(multi_year_dataset)

    def build_from_url(self, url: str) -> None:
        """Build simulation from a HuggingFace dataset URL.

        Args:
            url: HuggingFace URL in format
                "hf://owner/repo/path/to/file.h5[@revision]". The path may
                include folders.

        Raises:
            ValueError: If URL is not a HuggingFace URL, names a dataset
                repository (``hf://datasets/...``), or names no file after
                the owner and repository.
        """
        if not url.startswith("hf://"):
            raise ValueError(f"Non-HuggingFace URLs are currently not supported.")
        if url.startswith("hf://datasets/"):
            raise ValueError(
                f"Hugging Face dataset repositories are not supported: {url}. "
                "policyengine-core downloads hf:// files from model "
                "repositories (hf://owner/repo/path/to/file[@version]); "
                "download a file from a dataset repository first and pass "
                "its local path."
            )

        owner, repo, file_path, version = parse_hf_url(url)
        if not file_path or file_path.endswith("/"):
            raise ValueError(
                f"Invalid hf:// URL format: {url}. It names no file after the "
                "repository. Expected format: hf://owner/repo/path/to/file[@version]"
            )

        # Return early from in-memory cache if available: skips HDF5 reading,
        # uprating and enum encoding (~2.2s on the first load).
        cache_key = self._dataset_cache_key(url)
        if cache_key is not None and cache_key in _url_dataset_cache:
            multi_year_dataset = _url_dataset_cache[cache_key]
            self.dataset = multi_year_dataset
            self.build_from_multi_year_dataset(multi_year_dataset)
            self._restore_cgt_extension_provenance(multi_year_dataset)
            return

        dataset_file = download_huggingface_dataset(
            repo=f"{owner}/{repo}",
            repo_filename=file_path,
            version=version,
        )

        self.build_from_file(dataset_file, cache_key=url)

    def build_from_dataframe(self, df: pd.DataFrame) -> None:
        """Build simulation from a pandas DataFrame.

        The frame has one row per person, in the format
        ``to_input_dataframe()`` exports. A benefit unit or household value
        sits on the row of each member, and the benefit unit or household
        takes that value. See ``policyengine_uk.data.input_dataframe`` for
        how the frame names each person's benefit unit and household.

        The simulation loads the frame as the multi-year dataset it
        describes, which ``dataset`` then holds.

        Args:
            df: DataFrame with columns in format "variable_name__time_period"
        """
        dataset, replayed, identifiers = dataset_from_input_dataframe(
            df, self.tax_benefit_system, self.default_input_period
        )
        self.build_from_multi_year_dataset(dataset)
        if DATA_YEAR_KEY in df.attrs:
            replay_years = {
                period_(time_period).start.year for _, time_period, _ in replayed
            }
            replay_contracts = contracts_for_years(
                df.attrs.get(ISA_INCOME_CONTRACT_KEY, MISSING_CONTRACT), replay_years
            )
            self._isa_income_contracts.update(
                {
                    year: {**contract, "representation": "additive"}
                    for year, contract in replay_contracts.items()
                }
            )
        # Identifiers for the years the frame names them in that hold no
        # data, and so are not years of the dataset.
        for variable, time_period, values in identifiers:
            self.set_input(variable, time_period, values)
        # A dataset holds whole years only. Set each variable that the frame
        # also gives for other periods, such as months, from its columns in
        # the frame's order: a year's value spreads over the months not yet
        # set, so the order decides the months' values. An annual variable
        # given for years before the data has only those years replayed, so
        # its loaded years stay, frozen ones included.
        for variable, time_period, _ in replayed:
            self.delete_arrays(variable, time_period)
        # Loaded savings amounts that stay are ordinary interest already.
        loaded_savings = set(
            self.get_holder(SAVINGS_INTEREST).get_input_periods(self.branch_name)
        )
        for variable, time_period, values in replayed:
            if variable == SAVINGS_INTEREST:
                continue
            self.set_input(variable, time_period, values)

        # Replay savings in the incoming entry's representation. Core decides
        # which annual slots a month/span stores and what remains after prior
        # entries. Never subtract an exemption from the requested month or
        # mix a prior ordinary input into a gross residual calculation.
        def translate_stored_savings(to_gross):
            holder = self.get_holder(SAVINGS_INTEREST)
            translated = [
                (
                    stored,
                    np.array(holder.get_array(stored, self.branch_name))
                    + (1 if to_gross else -1) * self._isa_stored_exemption(stored),
                )
                for stored in holder.get_input_periods(self.branch_name)
                if stored not in loaded_savings
            ]
            for stored, amount in translated:
                self.set_input(SAVINGS_INTEREST, stored, amount)

        gross_mode = None
        for variable, time_period, values in replayed:
            if variable != SAVINGS_INTEREST:
                continue
            year = period_(time_period).start.year
            contract = contracts_for_years(
                df.attrs.get(ISA_INCOME_CONTRACT_KEY, MISSING_CONTRACT), [year]
            )[year]
            incoming_gross = contract["representation"] == "legacy_gross"
            if gross_mode is not None and gross_mode != incoming_gross:
                translate_stored_savings(to_gross=incoming_gross)
            self.set_input(variable, time_period, values)
            gross_mode = incoming_gross
        if gross_mode:
            translate_stored_savings(to_gross=False)

    def _complete_state_pension_components_for_export(self) -> None:
        """Keep annual State Pension component exports together."""
        components = (
            "basic_state_pension",
            "new_state_pension",
            "additional_state_pension",
        )
        variables = self.tax_benefit_system.variables
        if not all(
            name in variables and variables[name].definition_period == YEAR
            for name in components
        ):
            return

        # Core exports each variable once. Prepare the whole family before
        # a partial calculated pension becomes supplied overrides on reload.
        export_periods = {
            stored_period
            for name in components
            for stored_period in self.get_holder(name).get_known_periods()
            if stored_period.unit == YEAR and stored_period.size == 1
        }
        for stored_period in sorted(export_periods, key=lambda value: value.start):
            for name in components:
                self.calculate(name, stored_period)

    def input_to_export(self, variable_name: str, period: Period, values):
        """``values``, the input recorded for the variable and period, as a
        reloaded simulation has to be given it. An export holds a whole array,
        so the rows a situation gave nothing for take the values this
        simulation works out for them, not the default stored there."""
        holder = self.get_holder(variable_name)
        if unrelated_rows(holder, period, self.branch_name) is None:
            return values
        worked_out = np.asarray(self.calculate(variable_name, period))
        variable = self.tax_benefit_system.get_variable(variable_name)
        if variable.value_type is CoreEnum:
            return variable.possible_values.encode(worked_out)
        return worked_out

    def to_input_dataframe(
        self, include_computed_variables: bool = False
    ) -> pd.DataFrame:
        """Export the simulation's inputs as a DataFrame that
        ``Simulation(dataset=...)`` loads back.

        Export supplied values, including overrides of variables with formulas,
        for the periods they were set for. Calculated caches and values stored
        by the model itself are not supplied inputs. The new claimants the model
        draws are exported all the same (``EXPORTED_MODEL_VALUES``).
        The identifiers are also given for every whole year a column names,
        where a simulation built from the frame holds them, so that the
        default export loads back to a simulation that exports the same
        frame. See
        ``policyengine_uk.data.input_dataframe.with_identifiers_in_each_year``.

        With ``include_computed_variables=True``, this calls ``calculate`` to
        complete missing annual State Pension components and may populate
        calculated caches. The computed export is not a read-only view of
        existing caches.

        Args:
            include_computed_variables: If True, export every stored value,
                calculated ones included, as policyengine-core does. Complete
                annual State Pension components before exporting their values.
        """
        if include_computed_variables:
            self._complete_state_pension_components_for_export()

        frame = (
            super().to_input_dataframe(include_computed_variables=True)
            if include_computed_variables
            else input_dataframe(self)
        )
        frame = with_identifiers_in_each_year(frame, self.tax_benefit_system)
        years = {
            period_(str(column).split("__", 1)[1]).start.year
            for column in frame.columns
            if "__" in str(column)
        }
        frame.attrs[ISA_INCOME_CONTRACT_KEY] = contract_envelope(
            {year: simulation_contract(self, year) for year in years}
        )
        frame.attrs[SAVINGS_INCOME_PROJECTION_KEY] = resolve_savings_income_projection(
            getattr(self, "_savings_income_projection", None), None
        )
        if built_from_data(self):
            frame.attrs[DATA_YEAR_KEY] = int(min(self.dataset.years))
        return frame

    def build_from_dataset(self, dataset: Dataset) -> None:
        """Build simulation from a Dataset object.

        Args:
            dataset: PolicyEngine Dataset object containing simulation data
        """
        energy_price_basis = core_dataset_energy_price_basis(dataset)
        savings_income_projection = core_dataset_savings_income_projection(dataset)
        data: Dict[str, Dict[str, Union[float, int, str]]] = dataset.load_dataset()

        first_variable = data[list(data.keys())[0]]
        first_time_period = list(first_variable.keys())[0]

        def get_first_array(variable_name: str) -> np.ndarray:
            """Get the first time period's values for a variable."""
            time_period_values = data[variable_name]
            return time_period_values[first_time_period]

        # Populations use sorted group IDs; arrays in a Core dataset follow
        # the order of that period's supplied identifier array instead.
        group_orders = {
            entity: {
                period: np.argsort(ids) for period, ids in data[f"{entity}_id"].items()
            }
            for entity in ("benunit", "household")
        }
        # The export below keeps only the first period, and the rebuild
        # re-declares groups by their int32 identifiers: refuse data whose
        # stored columns either would change.
        check_identifiers(data)
        check_supplied_periods(
            data, self.tax_benefit_system, first_time_period, group_orders
        )

        # Build entity structure from IDs
        self.build_from_ids(
            *map(
                get_first_array,
                [
                    "person_id",
                    "person_benunit_id",
                    "person_household_id",
                    "benunit_id",
                    "household_id",
                ],
            ),
            year=period_(first_time_period).start.year,
        )

        self._isa_income_contracts = resolve_contracts(
            read_object_contract(dataset),
            read_h5_contract(getattr(dataset, "file_path", None)),
            [period_(first_time_period).start.year],
        )
        self._savings_income_projection = savings_income_projection

        # Match year-specific reports on the original IDs. Core stores only their
        # low 32 bits, and casting a large float directly can lose even those.
        preserved = (ONE_YEAR_FACTS | {"employment_income_tax_paid"}).intersection(data)
        report_ids = {
            self.tax_benefit_system.variables[name].entity.key: {}
            for name in preserved
            if name in self.tax_benefit_system.variables
        }

        def of_its_year(by_period, period, name):
            # What is stored for the period itself, for one that starts on the same
            # day (Core stores a month of a yearly input as a year from that
            # month), or for the year it starts in.
            if period in by_period:
                return by_period[period]
            for stored, value in by_period.items():
                if stored.start == period.start:
                    return value
            annual = period_(period.start.year)
            if annual in by_period or name not in ONE_YEAR_FACTS:
                return by_period.get(annual)
            # An annual report may have identifiers only for a month.
            # Never guess between conflicting orders in the same year.
            candidates = [
                value
                for stored, value in by_period.items()
                if stored.start.year == period.start.year
            ]
            if not candidates:
                return None
            if any(
                not np.array_equal(candidates[0], other) for other in candidates[1:]
            ):
                raise ValueError(f"Ambiguous identifier order for {name} in {annual}")
            return candidates[0]

        for variable in data:
            for time_period in data[variable]:
                if variable not in self.tax_benefit_system.variables:
                    continue
                values = data[variable][time_period]
                entity = self.tax_benefit_system.variables[variable].entity.key
                # Leave scalars for Core to normalize and validate against
                # the population size; only arrays have a group row order.
                if entity in group_orders and np.ndim(values) > 0:
                    orders = group_orders[entity]
                    if variable in preserved:
                        # A month's rows follow the identifiers of its year.
                        orders = {period_(key): orders[key] for key in orders}
                        order = of_its_year(orders, period_(time_period), variable)
                    else:
                        order = orders.get(time_period)
                    if order is None:
                        order = group_orders[entity][first_time_period]
                    values = np.asarray(values)[order]
                if variable in ENTITY_ID_VARIABLES and (
                    time_period == first_time_period
                    or (variable == f"{entity}_id" and entity in report_ids)
                ):
                    period = period_(time_period)
                    values = whole_identifiers(variable, values, period.start.year)
                    if variable == f"{entity}_id" and entity in report_ids:
                        report_ids[entity][period] = values
                self.set_input(variable, time_period, values)

        # Now convert to the new UKSingleYearDataset
        self.input_variables = self.get_known_variables()
        self.dataset = dataset

        # The export below only sees the first year. Keep the reports Core
        # actually stored, so a later report neither disappears nor causes
        # the first year's default to become a supplied input.
        reports = {}
        for name in preserved.intersection(self.input_variables):
            self.input_variables.remove(name)
            holder = self.get_holder(name)
            entity = holder.variable.entity.key
            ids_by_period = report_ids[entity]
            base_ids = ids_by_period[period_(first_time_period)]
            for period in holder.get_input_periods(self.branch_name):
                report = holder.get_array(period, self.branch_name)
                # The rebuild keeps the first year's rows. Only a period
                # in a year without stored IDs implicitly uses their original order.
                ids = of_its_year(ids_by_period, period, name)
                if ids is not None and ids is not base_ids:
                    positions = identifier_positions(ids, base_ids)
                    report = np.where(
                        positions >= 0, report[positions], holder.variable.default_value
                    )
                reports[name, period] = report

        dataset = UKSingleYearDataset.from_simulation(
            self,
            fiscal_year=first_time_period,
            energy_price_basis=energy_price_basis,
            savings_income_projection=savings_income_projection,
            _for_rebuild=True,
        )
        multi_year_dataset = self._extend_dataset_with_cgt_provenance(dataset)
        for name, period in list(reports):
            year = period.start.year
            if year in multi_year_dataset.years and period == period_(year):
                entity = self.get_holder(name).variable.entity.key
                getattr(multi_year_dataset[year], entity)[name] = reports.pop(
                    (name, period)
                )

        self.dataset = multi_year_dataset
        self.build_from_multi_year_dataset(multi_year_dataset)
        # Reports outside the projection horizon still apply in their own year.
        for (name, period), report in reports.items():
            self.set_input(name, period, report)
        self._restore_cgt_extension_provenance(multi_year_dataset)

    def build_from_single_year_dataset(self, dataset: UKSingleYearDataset) -> None:
        """Build simulation from a single-year UK dataset.

        Args:
            dataset: UKSingleYearDataset containing one year of data
        """

        # The snapshot of a situation says who was given nothing for an input.
        omissions = getattr(dataset, "_unrelated_omissions", None)
        year = int(dataset.time_period)
        dataset = self._extend_dataset_with_cgt_provenance(dataset)
        _pre_encode_enum_columns(dataset, self.tax_benefit_system)
        self.dataset = dataset
        self.build_from_multi_year_dataset(dataset)
        self._restore_cgt_extension_provenance(dataset)
        record_omissions_by_id(self, omissions, year)

    def build_from_multi_year_dataset(self, dataset: UKMultiYearDataset) -> None:
        """Build simulation from a multi-year UK dataset.

        Args:
            dataset: UKMultiYearDataset containing multiple years of data

        Raises:
            UKDatasetContractError: If a year's identifiers break the
                contract of ``policyengine_uk.data.entity_contract``, or a
                later year holds other people, groups or memberships than
                the first.
        """
        # Put every year's rows in the first year's order, matched by exact
        # identifier, so the positional reset and loading below read each
        # record's own values. The caller's tables are not reordered.
        source = dataset
        dataset = align_years(dataset)
        if self.disable_economic_assumptions:
            dataset = dataset.copy()
            reset_growthfactor_uprating(dataset)

        # The legacy gross projection/reset must finish before conversion.
        # Work on detached tables: a cached or caller-owned source is reusable.
        dataset = normalized_dataset(dataset)

        # Ensure enum columns are encoded and _enum_columns is populated so
        # that .person/.benunit/.household properties can decode back to strings.
        # Encode copies: the caller's dataset, aligned or not, stays as it was.
        if not any(dataset[y]._enum_columns for y in dataset.years):
            dataset = _detached_from(dataset, source)
            _pre_encode_enum_columns(dataset, self.tax_benefit_system)
        # Use first year to establish entity structure
        first_year = dataset[dataset.years[0]]
        self.build_from_ids(
            first_year.person.person_id,
            first_year.person.person_benunit_id,
            first_year.person.person_household_id,
            first_year.benunit.benunit_id,
            first_year.household.household_id,
            year=dataset.years[0],
        )
        self._isa_income_contracts = {
            year: copy.deepcopy(dataset[year].isa_income_contract)
            for year in dataset.years
        }
        self._savings_income_projection = dataset.savings_income_projection

        # Load variable values for all years
        for year in dataset.years:
            for entity, table in zip(dataset[year].table_names, dataset[year].tables):
                if entity in ("benunit", "household"):
                    # People are in the first year's order, as the population
                    # is; groups take the population's sorted order, without
                    # reordering the caller's table.
                    table = table.iloc[np.argsort(table[f"{entity}_id"].to_numpy())]
                for variable in table.columns:
                    if variable not in self.tax_benefit_system.variables:
                        continue
                    values = table[variable]
                    if variable in ENTITY_ID_VARIABLES:
                        # Store the whole numbers the contract checked, so a
                        # float identifier takes the 32-bit value its integer
                        # does, the one the collision check checked.
                        values = whole_identifiers(variable, values, year)
                    self.set_input(variable, year, values)

        # Retain the dataset actually loaded, including the copied base amounts
        # and price declaration when economic assumptions were disabled.
        self.dataset = dataset
        if self.disable_economic_assumptions:
            # The loader changed these future amounts even for an external
            # multi-year dataset; they are no longer unchanged supplied inputs.
            for variable in CGT_DATASET_INPUTS:
                for year in dataset.years[1:]:
                    if variable in dataset[year].person.columns:
                        self._label_cgt_input(
                            variable, period_(year), self._cgt_unknown_record()
                        )

    def _start_new_population(self, built_from_dataset: bool) -> None:
        """Record the new population's source, and drop what the simulation
        cached for the previous one, so rebuilding in place (e.g. a clone)
        never reads arrays sized for the old population."""
        self.built_from_dataset = built_from_dataset
        self.__dict__.pop("_has_unrelated_omissions", None)
        self.__dict__.pop("_state_pension_split_decisions", None)
        self.__dict__.pop("_entered_fractions", None)
        if getattr(self, "_fast_cache", None) is not None:
            self._fast_cache = {}
        if getattr(self, "_user_input_keys", None) is not None:
            # A clone shares this set with its original, so replace it.
            self._user_input_keys = set()
        # Origins and warning observations belong to the replaced population.
        # Use new containers so rebuilding a clone cannot alter its original.
        self._cgt_input_provenance = {}
        self._cgt_calculation_provenance = {}
        self._cgt_default_cutoffs = {}
        self._cgt_defaulted_periods = set()
        self._cgt_operation_inputs = set()
        self._cgt_warned_unused = False
        self._isa_income_contracts = {}
        self._savings_income_projection = None

    def build_from_ids(
        self,
        person_id: np.ndarray,
        person_benunit_id: np.ndarray,
        person_household_id: np.ndarray,
        benunit_id: np.ndarray,
        household_id: np.ndarray,
        *,
        year: Optional[int] = None,
    ) -> None:
        """Build simulation entities from ID arrays.

        Args:
            person_id: Array of person IDs
            person_benunit_id: Array mapping persons to benefit units
            person_household_id: Array mapping persons to households
            benunit_id: Array of benefit unit IDs
            household_id: Array of household IDs
            year: The year the arrays are taken from, which refusals name.
                The dataset routes pass it. A rebuild from the simulation's
                own populations (``subsample``) holds no one year's arrays
                and does not.

        Raises:
            UKDatasetContractError: If an ID is not a whole number, an ID
                repeats, two IDs of one entity become the same 32-bit
                integer, or a person's benefit unit or household is not one
                of the IDs given. The simulation is left as it was.

        Warns:
            EntityIdWarning: If an ID is outside the range of the variable
                that stores it, so that the stored ID differs from the one
                given.
        """
        # Every data source (DataFrame, dataset, file, URL) builds through
        # here, so the identity contract is checked here, before anything
        # changes.
        check_entity_tables(
            person_id,
            person_benunit_id,
            person_household_id,
            benunit_id,
            household_id,
            year=year,
        )
        self._start_new_population(built_from_dataset=True)
        from policyengine_core.simulations.simulation_builder import (
            SimulationBuilder,
        )  # Import here to avoid circular dependency

        # The callers store these columns as the variables' values after
        # building the entities, and exports and rebuilds read them from there.
        # The populations below take the arrays as given.
        for variable_name, ids in zip(
            ENTITY_ID_VARIABLES,
            (
                person_id,
                person_benunit_id,
                person_household_id,
                benunit_id,
                household_id,
            ),
        ):
            check_entity_ids(self.tax_benefit_system.variables[variable_name], ids)

        builder = SimulationBuilder()
        builder.populations = self.tax_benefit_system.instantiate_entities()

        # Declare entities
        builder.declare_person_entity("person", person_id)
        builder.declare_entity("benunit", np.unique(benunit_id))
        builder.declare_entity("household", np.unique(household_id))

        # Link persons to benefit units and households
        builder.join_with_persons(
            builder.populations["benunit"],
            person_benunit_id,
            np.array(["member"] * len(person_benunit_id)),
        )
        builder.join_with_persons(
            builder.populations["household"],
            person_household_id,
            np.array(["member"] * len(person_household_id)),
        )

        self.build_from_populations(builder.populations)

    def subsample(
        self,
        n: Optional[int] = None,
        frac: Optional[float] = None,
        seed=None,
        time_period=None,
        quantize_weights: bool = True,
    ) -> "Simulation":
        """Cut the simulation down to a weighted random sample of households.

        Draws ``n`` households with replacement and keeps each household
        drawn at least once, with its benefit units and people. So the sample
        holds at most ``n`` households. Only households with a positive
        weight in ``time_period`` can be drawn: with ``quantize_weights``
        (the default), each with probability proportional to that weight;
        without it, each with equal probability. A period before the first
        one the simulation was given household weights for has none, so the
        first given weights are used instead.

        Every value the simulation was given (from its dataset or through
        ``set_input``) is kept for the sampled records, for every period, and
        so is every value the model stored as its own (``set_model_value``),
        which stays the model's. So does the record of where each capital
        gains input came from, and what the dataset declared about how its
        amounts grow (its ISA income contracts and savings income series). Calculated values are dropped and recalculated
        on the sample, and the tracer starts again.

        Each supplied weight is replaced so that its total is unchanged in
        every period: a household's new weight is proportional to the number
        of times it was drawn, and also to its old weight without
        ``quantize_weights``. A zero weight stays zero. With
        ``quantize_weights``, a household's new weight in ``time_period``,
        averaged over draws, is its old one; in another period that holds
        only if the household's share of the total weight is the same there.

        ``baseline`` is replaced with a copy subsampled to the same
        households, which keeps its own policy and inputs. The baseline the
        simulation held before is left as it was, since another simulation
        (a clone of this one) can hold it too. ``dataset`` is replaced with
        the rows of the dataset the simulation was built from for the
        sampled records, with its weights rescaled in the same way. Like the
        dataset before, it holds whole years only, and not values set with
        ``set_input`` after the simulation was built.

        Args:
            n: The number of households to draw.
            frac: The number to draw as a share of all households, used when
                ``n`` is not given.
            seed: A number or text that fixes the draw. The same seed always
                draws the same households; without one, a fixed seed is used.
            time_period: Draw households by their weight in this period.
                Defaults to the default calculation period.
            quantize_weights: If false, draw households with a positive
                weight with equal probability, and make a household's new
                weight proportional to its old weight times the number of
                times it was drawn.

        Returns:
            This simulation, subsampled.
        """
        # Subsampling keeps one genuine input per period on each simulation
        # and its baselines. The rebuilt holder may store it in a new tier.
        origins = []
        source = self
        seen = set()
        while source is not None and id(source) not in seen:
            seen.add(id(source))
            origins.append(source._cgt_subsample_origins())
            source = getattr(source, "baseline", None)
        sampled = subsample_simulation(
            self,
            n=n,
            frac=frac,
            seed=seed,
            time_period=time_period,
            quantize_weights=quantize_weights,
        )
        for records in origins:
            sampled._cgt_input_provenance = {}
            for variable, period, origin in records:
                sampled._label_cgt_input(variable, period, origin)
            sampled = getattr(sampled, "baseline", None)
        return self

    def _cgt_subsample_origins(self) -> list:
        origins = []
        for variable, records in self._cgt_input_provenance.items():
            holder = self.get_holder(variable)
            for (branch, period, tier), origin in records.items():
                if (
                    branch == self.branch_name
                    and self._cgt_supplied_tier(holder, period, branch) == tier
                ):
                    origins.append((variable, period, origin.record.copy()))
        return origins

    def move_values(self, variable_donor: str, variable_target: str) -> None:
        """Move default-slot amounts into another variable.

        Ordinary moves snapshot this simulation and its immediate registered
        branches before writing, preserving named donor overrides. Recipients
        receive values on each simulation's active branch. Shorter finite
        periods move first, followed by eternal values. Equal calendar spans
        are deleted together only after each request retains a replayable
        recipient input.

        Accepted partial recipient writes and completed groups remain after
        an error; supplied donors in the unfinished group remain. Arbitrary
        custom-handler side effects and invalidated calculated caches are
        not rolled back. Capital gains pairs keep their separate origin path.

        Args:
            variable_donor: Variable to move values from.
            variable_target: Variable to move values to.
        """
        # The write covers the whole array, but a household that a situation
        # gave no donor value keeps what it was given for the recipient.
        kept = before_move(self, variable_donor, variable_target)
        if (
            variable_donor not in CGT_DATASET_INPUTS
            or variable_target not in CGT_INPUTS
        ):
            marks = self.__dict__.get("_entered_fractions")
            self._move_default_values(variable_donor, variable_target)
            move_marks(self, marks, variable_donor, variable_target)
        else:
            for simulation in list(self.branches.values()) + [self]:
                simulation._move_cgt_values(variable_donor, variable_target)
        after_move(self, variable_target, kept)

    def _move_default_values(self, variable_donor: str, variable_target: str) -> None:
        """Move ordinary default slots using snapshots and actual input stores."""
        simulations = {
            id(simulation): simulation
            for simulation in list(self.branches.values())
            if simulation is not self
        }
        simulations[id(self)] = self
        metadata = []
        for simulation in simulations.values():
            system = simulation.tax_benefit_system
            donor = system.get_variable(variable_donor, check_existence=True)
            target = system.get_variable(variable_target, check_existence=True)
            if donor.entity.key != target.entity.key:
                raise ValueError("Moved variables must belong to the same entity.")
            metadata.append((simulation, target, simulation.branch_name))
        if variable_donor == variable_target:
            return

        prepared = []
        for simulation, target, branch in metadata:
            holder = simulation.get_holder(variable_donor)
            recipient = simulation.get_holder(variable_target)
            if holder.population.count != recipient.population.count:
                raise ValueError("Moved variables must have matching population sizes.")
            periods = set(holder.get_known_periods("default"))
            if periods and target.is_neutralized:
                raise ValueError(
                    f"Cannot move values to neutralized {variable_target!r}."
                )
            if target.end is not None and any(
                requested.start > (target.end.year, target.end.month, target.end.day)
                for requested in periods
            ):
                raise ValueError(f"Cannot move values after {variable_target!r} ends.")
            prepared.append((simulation, holder, recipient, branch, periods))

        transfers = []
        for simulation, holder, recipient, branch, periods in prepared:
            disk, requests = _snapshot_default_stores(holder, periods)
            requests.sort(
                key=lambda request: (
                    request[0].unit == "eternity",
                    _period_length(request[0]),
                    request[0].start,
                    request[0].stop,
                    request[0].unit,
                    request[0].size,
                )
            )
            transfers.append((simulation, holder, recipient, branch, disk, requests))

        for simulation, holder, recipient, branch, disk, requests in transfers:

            def surviving_inputs(recorded):
                registered = getattr(simulation, "_user_input_keys", ()) or ()
                return {
                    key
                    for key in recorded
                    if key[0] == variable_target
                    and key[1] == branch
                    and key in registered
                    and recipient._stores_user_input(key[2], branch)
                }

            groups = groupby(
                requests, key=lambda request: (request[0].start, request[0].stop)
            )
            for _, group in groups:
                pending = list(group)
                witnesses = []
                for requested, amount in pending:
                    if amount is None:
                        amount = disk.get(requested, "default")
                    with simulation._record_stored_inputs(variable_target) as stored:
                        simulation.set_input(variable_target, requested, amount)
                    accepted = surviving_inputs(stored)
                    if not accepted:
                        raise ValueError(
                            f"{variable_target!r} did not retain an input for {requested}."
                        )
                    witnesses.append(accepted)
                if any(not surviving_inputs(witness) for witness in witnesses):
                    raise ValueError(
                        f"{variable_target!r} no longer retains every moved input."
                    )
                # Equal calendar spans can have distinct stored period keys.
                try:
                    for requested, _ in pending:
                        holder.delete_arrays(requested, "default")
                finally:
                    drop_missing_supplied_inputs(simulation, variable_donor)
                    drop_missing_model_values(simulation, variable_donor)

    def _move_cgt_values(self, variable_donor: str, variable_target: str) -> None:
        holder = self.get_holder(variable_donor)
        memory = holder._memory_storage
        disk = None
        transfers = []
        # Recipient writes can invalidate later donor slots. Keep the arrays
        # already in memory and use Core's file-sharing clone for disk slots.
        for period in holder.get_known_periods("default"):
            key = f"default:{period}"
            array = memory._arrays.get(key)
            tier = "memory"
            if array is None:
                tier = "disk"
                if disk is None:
                    disk = holder._disk_storage.clone()
            origin = self._cgt_slot_record(holder, period, "default", tier)
            if origin is None:
                origin = (
                    self._cgt_supplied_record()
                    if self._cgt_is_stored_input(holder, period, "default", tier)
                    else self._cgt_unknown_record()
                )
            transfers.append((period, array, key in memory._shared, origin))

        # Divide handlers use the inputs already stored for subperiods.
        transfers.sort(key=lambda move: _period_length(move[0]))
        transfers.reverse()
        while transfers:
            period, array, shared, origin = transfers.pop()
            if array is None:
                array = disk.get(period, "default")
            elif shared:
                # As with Core's copy on first read, a recipient handler can
                # mutate its argument without changing the parent's array.
                array = array.copy()
            with self._record_stored_inputs(variable_target, moved_origin=origin):
                self.set_input(variable_target, period, array)
            holder.delete_arrays(period, "default")

    def _calculate(self, variable_name: str, period: Period = None):
        # Core requires an indexed input to have no formula. Keep the legacy
        # CPI declaration, but carry split dataset BSP nominally after the
        # materialized horizon, including through Core's monthly conversion.
        if (
            variable_name == "bsp_reported"
            and period is not None
            and period.unit == "year"
            and period.size == 1
            and built_from_data(self)
        ):
            variable = self.tax_benefit_system.get_variable(variable_name)
            holder = self.get_holder(variable_name)
            inputs = holder.get_input_periods(self.branch_name)
            if (
                not variable.formulas
                and not variable.is_neutralized
                and variable.uprating
                == "gov.economic_assumptions.indices.obr.consumer_price_index"
                and period not in inputs
            ):
                source = max(
                    (
                        known
                        for known in inputs
                        if known.unit == "year" and known.start < period.start
                    ),
                    key=lambda known: (known.start, known.stop),
                    default=None,
                )
                if source is not None:
                    split = all(
                        source
                        in self.get_holder(name).get_input_periods(self.branch_name)
                        for name in BEREAVEMENT_SPLIT_INPUTS
                    )
                    # Track both dependencies even when either input is absent.
                    # Calculated defaults do not declare a completed split.
                    for name in BEREAVEMENT_SPLIT_INPUTS:
                        self.calculate(name, source)
                    if split:
                        return self.calculate(variable_name, source)
        if getattr(self, "_has_unrelated_omissions", False):
            value = self._value_with_unrelated_rows(variable_name, period)
            if value is not None:
                return value
        return super()._calculate(variable_name, period)

    def _value_with_unrelated_rows(self, variable_name: str, period: Period):
        """The input a situation gave some households, with the others' rows
        worked out as if it had not been entered. None where the engine's own
        answer stands (see ``policyengine_uk.utils.unrelated_inputs``)."""
        population = self.get_variable_population(variable_name)
        holder = population._holders.get(variable_name)
        if holder is None or not has_omissions(holder):
            return None
        variable = self.tax_benefit_system.get_variable(variable_name)
        if (
            period.unit != variable.definition_period
            # An input given for several years at once is stored for all of
            # them, and a formula works out one year.
            or period.size != 1
            or variable.is_neutralized
            or self._abolished(variable_name, period)
        ):
            return None
        stored = holder.get_array(period, self.branch_name)
        missing = unrelated_rows(holder, period, self.branch_name)
        if stored is not None and missing is None:
            return None
        if stored is None and not carries_filled_rows(self, variable, holder, period):
            return None
        filling = self.__dict__.setdefault("_filling_unrelated_rows", set())
        if (variable_name, period) in filling:
            return None
        # Core skips the fast cache for a mapped or traced read.
        kept = (getattr(self, "_fast_cache", None) or {}).get((variable_name, period))
        if kept is not None:
            return kept
        state = self._calculation_start()
        filling.add((variable_name, period))
        try:
            value = value_without_input(self, variable, holder, period)
        finally:
            filling.discard((variable_name, period))
            # A formula that reads its own earlier years ends in a spiral when
            # none holds an input. Core then deletes what every calculation on
            # the stack stored, which must not take the entered input.
            if stored is not None and self.invalidated_caches:
                self.invalidated_caches.discard((variable_name, period))
        if stored is None:
            if value is None:
                return None
        else:
            # Without a value to work out, it is the default. Core can store
            # something else there: a share of the default it spread over the
            # months, or a copy of the value given to a group listed before.
            if value is None:
                value = holder.default_array()
            value = fill_rows(missing, value, stored)
        # The holder keeps the input as entered, so only the fast cache holds
        # this. Number it as a store, so that what reads it counts as later
        # and an input that changes it drops both.
        holder._record_store(period, next_sequence_number())
        if hasattr(self, "_fast_cache") and self._may_keep(state):
            self._fast_cache[(variable_name, period)] = value
        return value

    def _capital_gains_projection_span(self, variable_name: str, period: Period):
        """The years a selected projection has to cover to give this input: the
        last one entered and the one asked for. None where it isn't needed."""
        if (
            self.tax_benefit_system.capital_gains_projection is None
            or variable_name not in CGT_INPUTS
        ):
            return None
        holder = self.get_holder(variable_name)
        annual_period = period.this_year
        if holder.get_array(annual_period, self.branch_name) is not None:
            return None
        entered = [
            p.start.year
            for p in holder.get_input_periods(self.branch_name)
            if p.unit == "year"
            and p.start < annual_period.start
            and holder.get_array(p, self.branch_name) is not None
        ]
        return (max(entered), annual_period.start.year) if entered else None

    def _carried_interest_beyond_projection(self, period: Period) -> bool:
        """Whether a gains projection the caller selected can't give this year.

        Capital Gains Tax stops there. Income Tax didn't read gains before
        2026-27 and goes on without the carried interest, with a warning.
        """
        projection = self.tax_benefit_system.capital_gains_projection
        spans = [
            self._capital_gains_projection_span(name, period) for name in CGT_INPUTS
        ]
        if all(span is None or projection.covers(*span) for span in spans):
            return False
        warnings.warn(
            f"Capital gains projection {projection.name!r} ends in "
            f"{projection.end_year}. Income Tax and National Insurance for "
            f"{period.start.year} leave out carried interest. Enter the year's gains "
            "or select a projection that covers it.",
            UnprojectedCarriedInterestWarning,
            stacklevel=2,
        )
        return True

    def calculate(
        self,
        variable_name: str,
        period: str = None,
        map_to: str = None,
        decode_enums: bool = False,
    ):
        if self._external_input_change_pending:
            if self._cgt_calculation_depth:
                # A formula on this simulation deleted a split-related value.
                # It can still hold results from before the deletion.
                raise RuntimeError(
                    "The State Pension split cache-reset contract was violated. "
                    "A split-related value was deleted during a calculation. "
                    "Call simulation.reset_calculations() before calculating again."
                )
            self._refresh_calculated_values()
        tracer: SimpleTracer = self.tracer
        if len(tracer.stack) == 0:
            self._install_switched_on_reforms()
            # Only decode enums to string values when we're not within
            # the simulation tree.
            decode_enums = True

        if period is None:
            period = self.default_calculation_period

        period = period_(period)

        # A cache hit in Core can bypass both formula and period validation.
        if variable_name in RECLAIM_VARIABLES:
            check_reclaim_calculation(variable_name, period)

        span = self._capital_gains_projection_span(variable_name, period)
        if span is not None:
            projection = self.tax_benefit_system.capital_gains_projection
            projection.validate_span(*span)

        if variable_name in SUPPLIED_INPUT_VARIABLES:
            # Rebuilding the populations leaves the input records of the
            # replaced holders behind (policyengine-core#605). Core can refill
            # the period with a derived value. Removing the obsolete key keeps
            # the input record consistent with the current holders.
            drop_missing_supplied_inputs(self, variable_name)

        draw_source = _UNCHECKED
        if variable_name in REGISTERED_DRAW_NAMES and built_from_data(self):
            # A stored draw: decide which supplied input core reads, after the
            # cleanups above and before core, and never answer from the fast
            # cache, which can outlive the value the check examined.
            draw_source = input_source(
                self.get_variable_population(variable_name), variable_name, period
            )
            fast_cache = getattr(self, "_fast_cache", None)
            if fast_cache:
                fast_cache.pop((variable_name, period), None)

        outer_calculation = self._cgt_calculation_depth == 0
        if outer_calculation:
            self._cgt_operation_inputs = set()
        record = None
        neutralized = False
        if variable_name in CGT_INPUTS:
            neutralized = self._cgt_is_neutralized(variable_name, period)
            record = self._cgt_calculation_record(variable_name, period, neutralized)
        self._cgt_calculation_depth += 1
        try:
            with calculation():
                if draw_source is _UNCHECKED or draw_source is None:
                    result = super().calculate(
                        variable_name, period, map_to=map_to, decode_enums=decode_enums
                    )
                else:
                    result = self._calculate_source_backed_draw(
                        variable_name, period, draw_source, map_to
                    )
            if record is not None:
                if neutralized:
                    self._cgt_defaulted_periods.add((variable_name, str(period)))
                else:
                    self._record_cgt_calculation(variable_name, period, record)
                self._cgt_operation_inputs.add((variable_name, str(period)))
        finally:
            self._cgt_calculation_depth -= 1
        if outer_calculation and self._cgt_operation_inputs:
            for input_period in sorted({p for _, p in self._cgt_operation_inputs}):
                self._warn_unused_cgt_projection(period_(input_period))
        return result

    def _calculate_source_backed_draw(self, variable_name, period, source, map_to):
        """Core's answer for a stored draw with a supplied source, checked
        against that source before it is mapped or returned."""
        raw = super().calculate(variable_name, period, map_to=None, decode_enums=False)
        check_draw_answer(self, variable_name, period, source, raw)
        if map_to is not None:
            entity = self.tax_benefit_system.get_variable(variable_name).entity.key
            return self.map_result(raw, entity, map_to)
        return raw

    def get_array(self, variable_name: str, period: Period):
        # Core's cache drops the day, so 15 July would read July's value.
        if variable_name in RECLAIM_VARIABLES:
            check_reclaim_start(period)
        return super().get_array(variable_name, period)

    def calculate_add(self, variable_name: str, period: Period = None, *args, **kwargs):
        # Core splits the period into months starting on the first.
        if variable_name in RECLAIM_VARIABLES:
            check_reclaim_calculation(variable_name, period)
        if variable_name in REGISTERED_DRAW_NAMES and built_from_data(self):
            check_option_request(self, variable_name, "calculate_add")
        with calculation():
            return super().calculate_add(variable_name, period, *args, **kwargs)

    def calculate_divide(
        self, variable_name: str, period: Period = None, *args, **kwargs
    ):
        if variable_name in REGISTERED_DRAW_NAMES and built_from_data(self):
            check_option_request(self, variable_name, "calculate_divide")
        with calculation():
            return super().calculate_divide(variable_name, period, *args, **kwargs)

    def calculate_output(self, variable_name: str, period: Period = None):
        if variable_name in REGISTERED_DRAW_NAMES and built_from_data(self):
            check_option_request(self, variable_name, "calculate_output")
        with calculation():
            return super().calculate_output(variable_name, period)

    def apply_dynamics(self, year: int):
        """Apply dynamics to the simulation for a specific year.

        Args:
            year: Year to apply dynamics for
        """
        # Apply OBR labour supply dynamics if enabled
        from policyengine_uk.dynamics.labour_supply import (
            apply_labour_supply_responses,
        )

        return apply_labour_supply_responses(self, year=str(year))

    def get_variable_dependencies(self, variable_name: str, depth: int = 1):
        if self._variable_dependencies is None:
            self._variable_dependencies = {}
            self._example_simulation = Simulation(
                situation={
                    "age": 30,
                },
                trace=True,
            )
            self._example_simulation.calculate("hbai_household_net_income")
            for variable in self._example_simulation.tax_benefit_system.variables:
                try:
                    dependencies = get_variable_dependencies(
                        variable, self._example_simulation
                    )
                    self._variable_dependencies[variable] = dependencies
                except Exception as e:
                    self._variable_dependencies[variable] = []

        if variable_name not in self._variable_dependencies:
            raise ValueError(
                f"Variable '{variable_name}' not found in simulation dependencies."
            )
        dependencies = self._variable_dependencies[variable_name]

        if depth <= 1:
            return dependencies

        all_dependencies = set(dependencies)
        for dep in dependencies:
            try:
                sub_dependencies = self.get_variable_dependencies(dep, depth - 1)
                all_dependencies.update(sub_dependencies)
            except ValueError:
                continue
        return list(all_dependencies)
