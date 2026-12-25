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
# from it, which copies its attributes: each choice compared, by variable.
COMPARED = "_compared_choices"
# How many comparisons of a choice can sit inside one another: the simulation's
# own, and the one a counterfactual makes with inputs changed. A counterfactual
# made inside that one keeps the choice it is given. Each level calls the whole
# tax calculation again, and Python limits how deep calls can go.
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
    compared = getattr(branch, COMPARED, {})
    outer = compared.get(variable)
    this = SimpleNamespace(
        period=period,
        system=branch.tax_benefit_system,
        people=branch.populations["person"].ids,
        choice=choice,
        inputs=inputs,
        nested=1 if outer is None else outer.nested + 1,
        kept=False,
    )
    setattr(branch, COMPARED, {**compared, variable: this})


def keep_compared_choice(branch, variable):
    """Make ``branch``, and every branch made from it, keep the choice being
    compared where it was made, whatever inputs it changes.

    Benefits that take income tax off earnings work the tax out again without
    the earnings. Where a reform makes benefits part of the tax being compared
    (one that pools spouses' incomes, say), a second comparison inside each of
    those would run the whole tax and benefit calculation inside itself again,
    deeper than Python allows. A comparison that ``branch`` later makes for
    itself is a new one, and is not affected."""
    compared = getattr(branch, COMPARED, {})
    if variable in compared:
        kept = SimpleNamespace(**{**vars(compared[variable]), "kept": True})
        setattr(branch, COMPARED, {**compared, variable: kept})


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
    # A branch of some households holds fewer people than the comparison did.
    order = np.argsort(compared.people)
    position = order[np.searchsorted(compared.people, person.ids, sorter=order)]
    choice = compared.choice[position]
    if compared.kept or compared.nested >= MOST_NESTED:
        return ~nobody, choice
    # A measurement under other rules is another question.
    if person.simulation.tax_benefit_system is not compared.system:
        return nobody, choice
    changed = np.zeros(person.count, dtype=bool)
    for name, values in compared.inputs.items():
        now = np.asarray(person(name, period))
        changed |= now != np.asarray(values)[position]
    return ~person.household.any(changed), choice
