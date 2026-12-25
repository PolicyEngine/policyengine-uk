"""The heads a user or dataset states, as keys to rank people by.

Where nobody states a head, ``is_benunit_head`` and ``is_household_head`` take
the eldest, and the first listed of two people the same age. So a tie broken by
either would follow listing order even where the other one is stated.
"""

import numpy as np

from policyengine_uk.utils.supplied_inputs import is_supplied_input


def stated_heads(person, period) -> tuple:
    """Keys for ``rank_members`` that put a stated head of the family first,
    then a stated head of the household. Empty where neither is stated."""
    keys = []
    for name in ("is_benunit_head", "is_household_head"):
        head = person(name, period)
        if is_supplied_input(person, name, period, head):
            keys.append(~np.asarray(head, dtype=bool))
    return tuple(keys)
