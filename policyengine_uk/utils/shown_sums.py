"""The sums that stay readable after a dated reform has replaced them."""

import copy

# What a variable adds up where it has no formula.
SUMS = ("adds", "subtracts")


class ShownSum(list):
    """The sum that a switched formula replaces.

    Core runs the formula and not the sum. The list is there for a caller's
    reform to read, extend or edit, and counts only once it was edited.
    """

    def __init__(self, terms):
        super().__init__(terms)
        self.shown = tuple(terms)


def shown_sum(value):
    return ShownSum(value) if isinstance(value, list) else value


def is_stated(value):
    """Whether somebody has stated the sum, rather than left it as shown."""
    if isinstance(value, ShownSum):
        return tuple(value) != value.shown
    return value is not None


def detach_shown_sums(variables):
    """Give a copied system its own lists: Core's copy shares them."""
    for variable in variables.values():
        for key in SUMS:
            if isinstance(getattr(variable, key), ShownSum):
                setattr(variable, key, copy.copy(getattr(variable, key)))
