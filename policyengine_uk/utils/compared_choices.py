"""The choice a branch works out tax on while the model weighs it: a landlord's
property allowance (``uses_property_allowance``) or a couple's Marriage
Allowance election (``makes_marriage_allowance_election``).

The branch stores the choice as a value it calculated, not as an input. So a
counterfactual made from it with inputs changed (a reform's charge on tax
without earnings, say) makes its own choice, as one made from the simulation
does once the choice is made. A choice a caller enters is an input, which every
counterfactual keeps."""

from types import SimpleNamespace

import numpy as np

# The attribute of a branch that compares a choice, and of every branch made
# from it, which copies its attributes: each choice compared or held, by variable.
COMPARED = "_compared_choices"
# The attribute of a counterfactual with inputs changed, and of every branch made
# from it.
COUNTERFACTUAL = "_has_changed_inputs"
# How many comparisons of a choice can sit inside one another: the simulation's
# own, and the one a counterfactual makes with inputs changed. A counterfactual
# made inside that one keeps the choice it is given. Each level calls the whole
# tax calculation again, and Python limits how deep calls can go. A
# counterfactual's comparison always counts as the second, also when the choice it
# was made after is settled. So the couple pays the tax their choice was weighed on.
MOST_NESTED = 2


def compare_choice(branch, variable, period, choice, inputs):
    """Make ``branch`` work out tax on ``choice``, each person's value of
    ``variable``, as a value it calculated.

    ``inputs`` are the values the choice turns on. A counterfactual that leaves
    them as they are keeps the choice (``choice_being_compared``)."""
    choice = np.array(choice)
    branch.delete_arrays(variable, period)
    branch.get_holder(variable).put_in_cache(
        choice, period, branch.branch_name, derived=True
    )
    outer = getattr(branch, COMPARED, {}).get(variable)
    nested = 1 if outer is None else outer.nested + 1
    if getattr(branch, COUNTERFACTUAL, False):
        nested = max(nested, MOST_NESTED)
    record_choice(branch, variable, period, choice, inputs, nested, False)


def hold_choice(branch, variable, period, choice, inputs):
    """Record a choice that ``branch`` holds while it compares another.

    A landlord's property allowance is settled before the couple's election is
    weighed. A counterfactual that leaves everything as it is keeps both. If it
    made one of them again, it could step out of the other too."""
    outer = getattr(branch, COMPARED, {}).get(variable)
    nested, kept = (0, False) if outer is None else (outer.nested, outer.kept)
    record_choice(branch, variable, period, choice, inputs, nested, kept)


def record_choice(branch, variable, period, choice, inputs, nested, kept):
    """What ``choice_being_compared`` reads in a counterfactual made from
    ``branch``. ``nested`` counts the comparisons of this choice around it."""
    this = SimpleNamespace(
        period=period,
        system=branch.tax_benefit_system,
        choice=np.array(choice),
        inputs=inputs,
        nested=nested,
        kept=kept,
    )
    set_compared_choices(branch, {**getattr(branch, COMPARED, {}), variable: this})


def set_compared_choices(branch, compared):
    """Give ``branch`` a record of its own, which replaces the one it shares with
    the simulation it was made from."""
    setattr(branch, COMPARED, compared)


def restrict_compared_choices(branch, kept):
    """Keep what ``branch`` records of each compared choice for the people at
    ``kept`` only, the positions of those a household subset holds.

    The record then stays in the order of the branch's people. Their identifiers
    could not say whose choice is whose, since the copies of a household share
    them and each copy can hold a choice of its own."""
    restricted = {}
    for variable, this in getattr(branch, COMPARED, {}).items():
        inputs = {
            name: np.asarray(values)[kept] for name, values in this.inputs.items()
        }
        restricted[variable] = SimpleNamespace(
            **{**vars(this), "choice": this.choice[kept], "inputs": inputs}
        )
    if restricted:
        set_compared_choices(branch, restricted)


def keep_compared_choice(branch, variable):
    """Make ``branch``, and every branch made from it, keep the choice being
    compared where it was made, whatever inputs it changes.

    Benefits that take income tax off earnings work the tax out again without
    the earnings. Where a reform makes benefits part of the tax being compared
    (one that pools spouses' incomes, say), a second comparison inside each of
    those would run the whole tax and benefit calculation inside itself again,
    deeper than Python allows. A comparison that ``branch`` later makes for
    itself is a new one, and is not affected. Nor is a choice held outside any
    comparison of it (``hold_choice``)."""
    if choice_to_keep(branch, variable):
        compared = getattr(branch, COMPARED)
        kept = SimpleNamespace(**{**vars(compared[variable]), "kept": True})
        set_compared_choices(branch, {**compared, variable: kept})


def choice_to_keep(simulation, variable):
    """Whether ``keep_compared_choice`` changes a branch made from ``simulation``:
    the choice is being compared, and is not kept already."""
    this = getattr(simulation, COMPARED, {}).get(variable)
    return this is not None and this.nested > 0 and not this.kept


def choice_being_compared(person, variable, period):
    """Where this simulation is a counterfactual made while a choice was being
    compared, the households it leaves as they were there, and that choice.

    Their choice is the one already being made. Making it again would go round in
    a circle, so they keep it. So does everyone where the tax is worked out again
    for a benefit (``keep_compared_choice``)."""
    nobody = np.zeros(person.count, dtype=bool)
    compared = getattr(person.simulation, COMPARED, {}).get(variable)
    if compared is None or compared.period != period:
        return nobody, nobody
    if compared.kept or compared.nested >= MOST_NESTED:
        return ~nobody, compared.choice
    # A measurement under other rules is another question.
    if person.simulation.tax_benefit_system is not compared.system:
        return nobody, compared.choice
    changed = np.zeros(person.count, dtype=bool)
    for name, values in compared.inputs.items():
        now = np.asarray(person(name, period))
        changed |= now != np.asarray(values)
    return ~person.household.any(changed), compared.choice
