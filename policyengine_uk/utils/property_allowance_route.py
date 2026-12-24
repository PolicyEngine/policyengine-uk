"""The property allowance route a branch works out tax on while the model compares
the two routes (``uses_property_allowance``)."""

from types import SimpleNamespace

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
