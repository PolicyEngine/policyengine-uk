"""Branches of a simulation that hold only some of its households.

A comparison that concerns a few households can run in a branch holding only
them, at a cost in proportion to those households rather than to the whole
population. Each household is worked out from its own members' values,
except in the formulas that read beyond their own households
(WHOLE_POPULATION_VARIABLES), which would give other values in a subset.

The branch starts from every value the simulation holds for those
households, inputs and calculated values alike, so what the simulation has
already worked out is not worked out again, and a value calculated in the
subset is the one the whole simulation would calculate. It takes each when it
first reads it (_TakenWhenRead).

A branch can also hold its households several times over, one copy after
another (``copies``), so that several cases, each set on a copy of its own,
are worked out in one calculation. The copies are separate households, so a
formula that keeps to each household's own members gives each copy what it
would give that household alone. The tests check this of the model's formulas.
A structural reform's own formula may read the whole population, so a caller
asks for one copy where a reform brings one (supplied_inputs.
uses_outside_definition).
"""

from contextlib import contextmanager
from typing import NamedTuple, Optional

import numpy as np

from policyengine_uk.utils.compared_choices import (
    COMPARED,
    restrict_compared_choices,
)

# Every formula that reads beyond its own households directly: a weighted
# total, a weighted rank or median, records spread by weight over the
# dataset, or an ancestor simulation's values (response_source, which a
# branch sharing its parent's rules uses to take the parent's labour supply
# response). What reads one of them (income_decile reads
# household_income_decile, say) is not listed: the tests follow what a subset
# actually works out, so they cover it. A household subset takes the whole
# population's value of those in TAKEN_FROM_WHOLE_POPULATION
# (whole_population_value). None of the income tax worked out here reads the
# wealth decile or the shareholdings under current law, but a reform's could,
# and neither depends on tax. Copies of a household would otherwise be ranked against each other,
# or share out one household's holding. None of the others feeds income tax or
# any benefit, so the elections never work them out.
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
    {
        "consumption_shareholding",
        "employment_income_behavioral_response",
        "household_wealth_decile",
        "months_since_last_birthday",
        "shareholding",
    }
)

# The attribute of a household subset (and of each branch made from it, which
# copies its attributes) naming the simulation it was made from and the
# positions there of the people it holds.
WHOLE_POPULATION = "_household_subset_of"

# The attribute of a simulation holding the branches its formulas share (see
# utils.shared_calculations).
SHARED_CALCULATIONS = "_shared_calculations"


class _Taking(NamedTuple):
    """What to take from a whole simulation's values, for a branch's entities."""

    whole: np.ndarray  # the whole simulation's array
    kept: np.ndarray  # the positions there of the branch's entities, in order
    copies: int  # how many times over ``kept`` names them


class _TakenWhenRead(np.ndarray):
    """The whole simulation's values of a variable, in a branch holding some of
    its entities, which has not read them yet.

    policyengine-core shares a new branch's values with its parent, and copies
    each when the branch first reads it (Simulation.get_branch), by calling the
    stored array's ``copy``. Here that takes the values of the branch's
    entities. A comparison reads few of the values its branch holds, so taking
    them all at the start would need more memory than the comparison itself.

    Until then, read as any other array, this is the whole simulation's values.
    """

    taking: Optional[_Taking] = None

    @classmethod
    def of(cls, values, kept, copies, kept_of_whole):
        """What stands for ``values`` at ``kept``. ``kept_of_whole`` is a
        dictionary that the values of one entity share."""
        if isinstance(values, cls):
            # A subset of a subset takes its values from the whole simulation.
            # Its values share the positions there, which take up more memory
            # than most values do.
            values, earlier, _ = values.taking
            if id(earlier) not in kept_of_whole:
                kept_of_whole[id(earlier)] = earlier[kept]
            kept = kept_of_whole[id(earlier)]
        waiting = values.view(cls)
        waiting.taking = _Taking(values, kept, copies)
        return waiting

    def __array_finalize__(self, source):
        # A branch of the branch gets a view, which stands for the same values.
        self.taking = getattr(source, "taking", None)

    def copy(self, order="C"):
        return _for_each_copy(*self.taking)


class HouseholdSubset:
    """A simulation holding some of another's households, and where their
    people are in it.

    ``simulation`` is the branch holding the households, or the simulation
    itself where it already holds each once and no others, or where a subset
    cannot be made.
    ``person`` holds the positions of the branch's people in the simulation,
    those of each copy after those of the one before, or None where
    ``simulation`` is the simulation itself. ``copies`` is how many times the
    branch holds its households: 1 for the simulation itself.
    """

    def __init__(
        self, simulation, person: Optional[np.ndarray], count: int, copies: int = 1
    ):
        self.simulation = simulation
        self.person = person
        self.count = count
        self.copies = copies
        self.keep_baselines = False

    def members(self, copy: int) -> slice:
        """Where the people of one copy, counted from 0, are in the subset."""
        if self.person is None:
            return slice(None)
        size = len(self.person) // self.copies
        return slice(copy * size, (copy + 1) * size)

    def take(self, values: np.ndarray) -> np.ndarray:
        """The subset's people's values from an array over everyone, the
        same for each copy."""
        return values if self.person is None else values[self.person]

    def take_each(self, values: list[np.ndarray]) -> np.ndarray:
        """The subset's people's values from an array over everyone for each
        copy, in order."""
        if len(values) != self.copies:
            raise ValueError(
                f"Expected values for {self.copies} copies, got {len(values)}."
            )
        if self.person is None:
            return values[0]
        each_copy = [
            own[self.person[self.members(copy)]] for copy, own in enumerate(values)
        ]
        # NumPy's concatenate drops a masked array's mask.
        if any(np.ma.isMaskedArray(own) for own in each_copy):
            return np.ma.concatenate(each_copy)
        return np.concatenate(each_copy)

    def one_copy(self, values: np.ndarray, copy: int = 0) -> np.ndarray:
        """One copy's values, from an array over the subset's people."""
        return values[self.members(copy)]

    def expand(self, values: np.ndarray) -> np.ndarray:
        """An array over everyone from one copy's values, with nil for the
        people the subset leaves out."""
        if self.person is None:
            return values
        people = self.person[self.members(0)]
        if len(people) == self.count:
            # Everyone is in it, so the values stand as they are, mask included.
            return values
        result = np.zeros(self.count, dtype=np.asarray(values).dtype)
        result[people] = values
        return result


@contextmanager
def household_subset(simulation, name: str, people: np.ndarray, copies: int = 1):
    """A HouseholdSubset of ``simulation`` holding the households of the
    people where ``people`` is true, ``copies`` times over, dropped when the
    block ends.

    Where every household is kept once, or a subset cannot be made (a value
    kept on disk, a benefit unit or other group spanning households kept and
    left out, or a baseline holding other people), it is the simulation
    itself, whose ``copies`` is 1 whatever was asked for.
    """
    households = simulation.populations["household"].any(np.asarray(people, dtype=bool))
    count = simulation.populations["person"].count
    made = []
    try:
        subset = None
        if copies > 1 or not households.all():
            subset = _subset(simulation, name, households, copies, made)
        if subset is None:
            yield HouseholdSubset(simulation, None, count)
        else:
            branch, person = subset
            selected = HouseholdSubset(branch, person, count, copies)
            yield selected
            if selected.keep_baselines:
                # The first branch is temporary. Its restricted baselines
                # now belong to the calculations kept by the caller.
                while len(made) > 1:
                    source, baseline = made.pop()
                    source.branches.pop(baseline.branch_name, None)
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


def _subset(simulation, name, households, copies, made):
    """The branch holding the kept households and the positions of its people
    in ``simulation``, or None where it cannot be made. Records each branch
    it makes in ``made``."""
    positions = _positions(simulation, households, copies)
    if positions is None or not all(
        _can_restrict(each) and _holds_the_same_entities(simulation, each)
        for each in _with_baselines(simulation)
    ):
        return None
    branch = _restricted_branch(simulation, name, positions, copies, made)
    return branch, positions["person"]


def _positions(simulation, households, copies):
    """For each population, the positions of the entities in the kept
    households, once for each copy, or None where a group has members in kept
    and left out households."""
    people = simulation.populations["household"].members_entity_id
    kept_people = households[people]
    positions = {"person": np.tile(np.flatnonzero(kept_people), copies)}
    for key, population in simulation.populations.items():
        if key == "person":
            continue
        members = np.asarray(population.members_entity_id)
        kept = np.zeros(population.count, dtype=bool)
        kept[members[kept_people]] = True
        if (kept[members] != kept_people).any():
            return None
        positions[key] = np.tile(np.flatnonzero(kept), copies)
    return positions


def _baseline_of(simulation):
    """The simulation ``simulation`` reads current law from, or None."""
    return getattr(simulation, "baseline", None)


def _with_baselines(simulation) -> list:
    """``simulation``, its baseline, the baseline's own, and so on."""
    found = []
    while simulation is not None and not any(simulation is each for each in found):
        found.append(simulation)
        simulation = _baseline_of(simulation)
    return found


def _length(values) -> int:
    """How many entities an array a simulation stores is for."""
    return len(values.taking.kept if isinstance(values, _TakenWhenRead) else values)


def _can_restrict(simulation) -> bool:
    """Whether a branch of ``simulation`` can hold some of its entities."""
    return all(
        holder._disk_storage is None
        and all(
            np.ndim(values) == 1 and _length(values) == population.count
            for values in holder._memory_storage._arrays.values()
        )
        for population in simulation.populations.values()
        for holder in population._holders.values()
    )


def _holds_the_same_entities(simulation, other) -> bool:
    return all(
        other.populations[key].count == population.count
        and np.array_equal(other.populations[key].ids, population.ids)
        for key, population in simulation.populations.items()
    )


def _restricted_branch(simulation, name, positions, copies, made):
    """A branch of ``simulation`` holding the entities at ``positions``, and
    reading current law from a branch of its baseline holding the same.

    It is the branch ``made`` already records for the simulation, if any: two
    simulations can each be the other's baseline."""
    for source, branch in made:
        if source is simulation:
            return branch
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    made.append((simulation, branch))
    _restrict(branch, positions, copies)
    # Current-law values supplied for the simulation's people are not the
    # branch's. Core tells them apart by their number alone, which copies can
    # match. The branch reads current law from its own restricted baseline.
    branch.__dict__["_supplied_current_law"] = None
    branch.macro_cache_read = False
    setattr(branch, WHOLE_POPULATION, (simulation, positions))
    baseline = _baseline_of(simulation)
    if baseline is not None and baseline is not simulation:
        branch.baseline = _restricted_branch(baseline, name, positions, copies, made)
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


def _restrict(branch, positions, copies) -> None:
    """Keep only the entities at ``positions`` in a new branch: its
    populations and every value it holds.

    Each copy of an entity keeps its identifier, so a draw made from the
    identifier is the same in every copy.
    """
    people = positions["person"]
    for key, population in branch.populations.items():
        kept = positions[key]
        kept_of_whole = {}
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
                # Core copies an array at its first read only where the branch
                # shares it with its parent, so take any other's values now.
                arrays[storage_key] = (
                    _TakenWhenRead.of(values, kept, copies, kept_of_whole)
                    if storage_key in storage._shared
                    else _for_each_copy(values, kept, copies)
                )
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
        if key != "person":
            size = len(kept) // copies
            new_position = np.full(population.count, -1)
            new_position[kept[:size]] = np.arange(size)
            in_first_copy = new_position[
                np.asarray(population.members_entity_id)[people]
            ]
            copy_of_person = np.repeat(np.arange(copies), len(people) // copies)
            population.members_entity_id = in_first_copy + size * copy_of_person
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
    from policyengine_uk.utils.current_law import restrict_snapshot

    restrict_snapshot(branch, positions)
    # The exact pennies of large entries, recorded by person.
    pennies = getattr(branch, "_childcare_pennies", None)
    if pennies:
        branch._childcare_pennies = {
            key: {
                row: entries[person]
                for row, person in enumerate(people.tolist())
                if person in entries
            }
            for key, entries in pennies.items()
        }
    restrict_compared_choices(branch, people)
    branch._fast_cache = {}


def _for_each_copy(values, kept, copies):
    """The values at ``kept``, which names the same entities for each copy.

    For more than about a thousand entries, repeating one copy's values takes
    less work than picking out every copy's, and a branch can hold thousands
    of arrays. An enum or masked array holds more than its values, which
    indexing keeps and repeating would lose, so all its copies are picked out.
    """
    if copies == 1 or len(kept) < 1_000 or type(values) is not np.ndarray:
        return values[kept]
    return np.concatenate([values[kept[: len(kept) // copies]]] * copies)


def release_branch(branch) -> None:
    """Free the arrays held by a dropped branch, by any branch left in it and by
    those its formulas share.

    policyengine-core records each new branch in every calculation then under
    way, which keeps the branch until they finish. Without this, a dropped
    branch's arrays would last until the calculation that asked for the
    comparison (household net income, say) ended. They are dropped directly:
    deleting values through the branch would record a change in each of those
    calculations, though nothing reads the branch again.
    """
    while branch.branches:
        release_branch(branch.branches.popitem()[1])
    for shared in branch.__dict__.pop(SHARED_CALCULATIONS, {}).values():
        release_branch(shared)
    for key, population in branch.populations.items():
        population._holders.clear()
        population.ids = []
        if key != "person":
            population.members_entity_id = None
            population._members_role = None
            population._members_position = None
            population._ordered_members_map = None
    branch._fast_cache = {}
    # A clone or another branch can share these, so they are not emptied.
    for name in (
        "_model_values",
        "_entered_fractions",
        "_childcare_pennies",
        "_current_law",
        "_built_inputs",
        "_held_deductions",
        "_state_pension_split_decisions",
        COMPARED,
        WHOLE_POPULATION,
    ):
        branch.__dict__.pop(name, None)


def _drop(made) -> None:
    """Drop the branches made for a subset, the latest first, and free their
    arrays."""
    for simulation, branch in reversed(made):
        simulation.branches.pop(branch.branch_name, None)
        release_branch(branch)
