"""The property allowance route a branch works out tax on while the model compares
the two routes (``uses_property_allowance``)."""

from types import SimpleNamespace

import numpy as np

# The attribute of a branch that compares a route, and of every branch made from
# it, which copies its attributes: the route compared, and what it was for.
COMPARED_ROUTE = "_compared_property_allowance_route"


def keep_compared_route(branch):
    """Make ``branch``, and every branch made from it, keep the route being
    compared where it was made, whatever inputs it changes.

    Benefits that take income tax off earnings work the tax out again without
    the earnings. Where a reform makes benefits part of the tax being compared
    (one that pools spouses' incomes, say), a second comparison of routes inside
    each of those would run the whole tax and benefit calculation inside itself
    again, deeper than Python allows. A comparison that ``branch`` later makes
    for itself is a new one, and is not affected."""
    compared = getattr(branch, COMPARED_ROUTE, None)
    if compared is not None:
        kept = SimpleNamespace(**{**vars(compared), "kept": True})
        setattr(branch, COMPARED_ROUTE, kept)


# The attribute of a branch that weighs a Marriage Allowance election the model
# has not made yet, and of every branch made from it: the year of the election.
PROPOSED_ELECTION = "_proposed_marriage_allowance_election"
ELECTION_INPUTS = (
    "makes_marriage_allowance_election",
    "marriage_allowance_relinquished",
    "marriage_allowance_if_income_conditions_met",
)


def propose_election(branch, period):
    """Mark ``branch`` as weighing an election the model has not made yet, so
    that ``drop_proposed_election`` can tell it from one a caller entered."""
    setattr(branch, PROPOSED_ELECTION, period)


def drop_proposed_election(branch, period):
    """Let each route that ``branch`` compares bring its own election.

    ``branch`` compares a route in a counterfactual with inputs changed (income
    without earnings, say). If the counterfactual came from a branch that weighs
    an election, it holds that election as an input. A counterfactual made from
    the simulation once the election is made works the election out again
    instead. The route must be the same in both, or the model weighs the
    election on a charge the couple does not then pay. An election a caller
    entered stays."""
    if getattr(branch, PROPOSED_ELECTION, None) != period:
        return
    for name in ELECTION_INPUTS:
        held = branch.get_array(name, period)
        if held is not None:
            # Setting an input drops the values that may have been calculated
            # from the election; then the input goes too.
            branch.set_input(name, period, np.zeros_like(held))
            branch.delete_arrays(name, period)
    setattr(branch, PROPOSED_ELECTION, None)
