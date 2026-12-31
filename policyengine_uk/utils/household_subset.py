"""Branches of a simulation that hold only some of its households.

A comparison that concerns a few households can run in a branch holding only
them, at a cost in proportion to those households rather than to the whole
population. Each household is worked out from its own members' values,
except in the formulas that read beyond their own households
(WHOLE_POPULATION_VARIABLES), which would give other values in a subset.

The branch starts from every value the simulation holds for those
households, inputs and calculated values alike, so what the simulation has
already worked out is not worked out again, and a value calculated in the
subset is the one the whole simulation would calculate.
"""

from contextlib import contextmanager
from typing import Optional

import numpy as np

# Every formula that reads beyond its own households directly: a weighted
# total, a weighted rank or median, records spread by weight over the
# dataset, or an ancestor simulation's values (response_source, which a
# branch sharing its parent's rules uses to take the parent's labour supply
# response). What reads one of them (income_decile reads
# household_income_decile, say) is not listed: the tests follow what a subset
# actually works out, so they cover it. A household subset takes the whole
# population's value of those in TAKEN_FROM_WHOLE_POPULATION
# (whole_population_value). None of the others feeds income tax or any
# benefit, so the property allowance election never works them out.
#
# Tests in test_household_subset.py keep it so. One fails if a formula reads
# a population weight, ranks, takes a median, spreads records or walks up to
# an ancestor and is not listed here, or is listed and no longer does. One
# fails if a function walks up the parent_branch chain without having been
# reviewed. One fails if a subset works out a listed formula not in
# TAKEN_FROM_WHOLE_POPULATION, under current law or with labour supply
# responses. A formula that comes to need one there has to take its
# whole-population value, as months_since_last_birthday does.
WHOLE_POPULATION_VARIABLES = frozenset(
    {
        "attends_private_school",
        "carbon_tax",
        "consumption_shareholding",
        "education_budget_change",
        "employer_ni_response_capital_incidence",
        "employer_ni_response_consumer_incidence",
        "employment_income_behavioral_response",
        "household_income_decile",
        "household_income_decile_ahc",
        "household_wealth_decile",
        "in_relative_poverty_ahc",
        "in_relative_poverty_bhc",
        "months_since_last_birthday",
        "nhs_budget_change",
        "other_public_spending_budget_change",
        "pre_budget_change_ons_household_income_decile",
        "shareholding",
    }
)
# Those a household subset takes from the whole population.
TAKEN_FROM_WHOLE_POPULATION = frozenset(
    {"employment_income_behavioral_response", "months_since_last_birthday"}
)

# The attribute of a household subset (and of each branch made from it, which
# copies its attributes) naming the simulation it was made from and the
# positions there of the people it holds.
WHOLE_POPULATION = "_household_subset_of"

# The attribute of a simulation holding the branches its formulas share (see
# utils.shared_calculations).
SHARED_CALCULATIONS = "_shared_calculations"


class HouseholdSubset:
    """A simulation holding some of another's households, and where their
    people are in it.

    ``simulation`` is the branch holding the households, or the simulation
    itself where it already holds no others or a subset cannot be made.
    ``person`` holds the positions of the branch's people in the simulation,
    or None where ``simulation`` is the simulation itself.
    """

    def __init__(self, simulation, person: Optional[np.ndarray], count: int):
        self.simulation = simulation
        self.person = person
        self.count = count

    def take(self, values: np.ndarray) -> np.ndarray:
        """The subset's people's values from an array over everyone."""
        return values if self.person is None else values[self.person]

    def expand(self, values: np.ndarray) -> np.ndarray:
        """An array over everyone from the subset's people's values, with
        nil for the people the subset leaves out."""
        if self.person is None:
            return values
        result = np.zeros(self.count, dtype=np.asarray(values).dtype)
        result[self.person] = values
        return result


@contextmanager
def household_subset(simulation, name: str, people: np.ndarray):
    """A HouseholdSubset of ``simulation`` holding the households of the
    people where ``people`` is true, dropped when the block ends.

    Where every household is kept, or a subset cannot be made (a value kept
    on disk, a benefit unit or other group spanning households kept and left
    out, or a baseline holding other people), it is the simulation itself.
    """
    households = simulation.populations["household"].any(np.asarray(people, dtype=bool))
    count = simulation.populations["person"].count
    made = []
    try:
        subset = None
        if not households.all():
            subset = _subset(simulation, name, households, made)
        if subset is None:
            # Drop any branch made before the subset turned out impossible.
            _drop(made)
            made.clear()
            yield HouseholdSubset(simulation, None, count)
        else:
            branch, person = subset
            yield HouseholdSubset(branch, person, count)
    finally:
        _drop(made)


def whole_population_value(population, variable: str, period):
    """In a household subset, the value of ``variable`` for each member of
    ``population`` in the whole population; None elsewhere."""
    whole = getattr(population.simulation, WHOLE_POPULATION, None)
    if whole is None:
        return None
    source, positions = whole
    return source.populations[population.entity.key](variable, period)[
        positions[population.entity.key]
    ]


def _subset(simulation, name, households, made):
    """The branch holding the kept households and the positions of its people
    in ``simulation``, or None where it cannot be made. Records each branch
    it makes in ``made``."""
    positions = _positions(simulation, households)
    if positions is None:
        return None
    memo = {}
    branch = _restricted_branch(simulation, name, positions, made, memo)
    if branch is None:
        return None
    return branch, positions["person"]


def _positions(simulation, households):
    """For each population, the positions of the entities in the kept
    households, or None where a group has members in kept and left out
    households."""
    people = simulation.populations["household"].members_entity_id
    kept_people = households[people]
    positions = {"person": np.flatnonzero(kept_people)}
    for key, population in simulation.populations.items():
        if key == "person":
            continue
        members = np.asarray(population.members_entity_id)
        kept = np.zeros(population.count, dtype=bool)
        kept[members[kept_people]] = True
        if (kept[members] != kept_people).any():
            return None
        positions[key] = np.flatnonzero(kept)
    return positions


def _restricted_branch(simulation, name, positions, made, memo):
    """A branch of ``simulation`` holding the entities at ``positions``, with
    a baseline restricted to the same entities, or None where it cannot be
    made."""
    if id(simulation) in memo:
        return memo[id(simulation)]
    if any(
        holder._disk_storage is not None
        for population in simulation.populations.values()
        for holder in population._holders.values()
    ):
        return None
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    made.append((simulation, name))
    memo[id(simulation)] = branch
    if not _restrict(branch, positions):
        return None
    branch.macro_cache_read = False
    setattr(branch, WHOLE_POPULATION, (simulation, positions))
    baseline = getattr(simulation, "baseline", None)
    if baseline is not None and baseline is not simulation:
        if any(
            baseline.populations[key].count != population.count
            or not np.array_equal(baseline.populations[key].ids, population.ids)
            for key, population in simulation.populations.items()
        ):
            return None
        restricted = _restricted_branch(baseline, name, positions, made, memo)
        if restricted is None:
            return None
        branch.baseline = restricted
    return branch


# What policyengine-core gives each holder, whether or not it holds a value.
_OF_EVERY_HOLDER = frozenset(
    {"population", "simulation", "variable", "_memory_storage"}
)


def _has_record(holder) -> bool:
    """Whether a holder has a record about its inputs, such as whom they left
    out.

    Anything set on it that core doesn't give every holder counts as one,
    unless it is None, False or an empty dictionary: every attribute known
    today says nothing then. A kind added later that means something in one of
    those states has to be named here."""
    return not all(
        value is None or value is False or (isinstance(value, dict) and not value)
        for name, value in vars(holder).items()
        if name not in _OF_EVERY_HOLDER
    )


def _restrict(branch, positions) -> bool:
    """Keep only the entities at ``positions`` in a new branch: its
    populations and every value it holds. False where a held value is not one
    per entity."""
    people = positions["person"]
    for key, population in branch.populations.items():
        kept = positions[key]
        # Core creates holders on demand. A simulation built from tables can
        # have an empty one for nearly every variable. Leave those out so
        # each election and Gift Aid branch need not clone them all again.
        holders = population._holders
        for name, holder in list(holders.items()):
            storage = holder._memory_storage
            arrays = storage._arrays
            if not arrays and not _has_record(holder):
                del holders[name]
                continue
            for storage_key, values in list(arrays.items()):
                if np.ndim(values) != 1 or len(values) != population.count:
                    return False
                arrays[storage_key] = values[kept]
            omissions = getattr(holder, "_split_omissions", None)
            if omissions:
                holder._split_omissions = {
                    slot: missing[kept] for slot, missing in omissions.items()
                }
            omissions = getattr(holder, "_unrelated_omissions", None)
            if omissions:
                holder._unrelated_omissions = {
                    slot: missing[kept] for slot, missing in omissions.items()
                }
            # Compare later September writes with the same people as the mask.
            september = getattr(holder, "_september_inputs", None)
            if september:
                holder._september_inputs = {
                    slot: values[kept] for slot, values in september.items()
                }
            # The branch's arrays are its own copies now, not views of its
            # parent's (see InMemoryStorage.clone).
            storage.__dict__.pop("_shared", None)
        if key != "person":
            new_position = np.full(population.count, -1)
            new_position[kept] = np.arange(len(kept))
            population.members_entity_id = new_position[
                np.asarray(population.members_entity_id)[people]
            ]
            if population._members_role is not None:
                population._members_role = population._members_role[people]
            if population._members_position is not None:
                population._members_position = population._members_position[people]
            population._ordered_members_map = None
        population.ids = np.asarray(population.ids)[kept]
        population.count = len(kept)
    # Values a scenario stored as the model's (see utils.supplied_inputs).
    model_values = getattr(branch, "_model_values", None)
    if model_values:
        for key, values in list(model_values.items()):
            entity = branch.tax_benefit_system.get_variable(key[0]).entity.key
            model_values[key] = values[positions[entity]]
    # Entries whose fraction of a penny float32 dropped (see
    # utils.entered_fractions).
    marks = getattr(branch, "_entered_fractions", None)
    if marks:
        entities = branch.tax_benefit_system
        branch._entered_fractions = {
            key: lost[positions[entities.get_variable(key[0]).entity.key]]
            for key, lost in marks.items()
        }
    branch._fast_cache = {}
    return True


def release_branch(branch) -> None:
    """Release the arrays of a dropped branch, of any branches it still has
    and of those its formulas share.

    policyengine-core keeps each branch until the outermost calculation under
    way ends, so without this they would last as long."""
    for child in list(getattr(branch, "branches", {}).values()):
        release_branch(child)
    for shared in branch.__dict__.pop(SHARED_CALCULATIONS, {}).values():
        release_branch(shared)
    if hasattr(branch, "branches"):
        branch.branches.clear()
    for population in branch.populations.values():
        population._holders.clear()
    if hasattr(branch, "_fast_cache"):
        branch._fast_cache = {}
    if hasattr(branch, "_model_values"):
        branch._model_values = {}
    branch.__dict__.pop(WHOLE_POPULATION, None)


def _drop(made) -> None:
    """Drop the branches made for a subset, the latest first, and release
    their copied arrays immediately.

    policyengine-core records each created branch in active calculations,
    which keeps the branch object alive until the outer calculation ends.
    Clearing the popped branch's holders (and any remaining child branches)
    prevents sliced copies of large microsimulation arrays from remaining
    pinned in memory.
    """
    for simulation, name in reversed(made):
        branch = simulation.branches.pop(name, None)
        if branch is not None:
            release_branch(branch)
