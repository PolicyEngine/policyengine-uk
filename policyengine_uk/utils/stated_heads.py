"""The heads of the family and the household, as keys to rank people by.

Where nobody states the head of a family, ``is_benunit_head`` takes the eldest,
and the first listed of two people the same age. So a tie broken by it would
follow listing order even where the head of the household is stated.
"""

import numpy as np

from policyengine_uk.utils.supplied_inputs import is_supplied_input


def stated_heads(person, period) -> tuple:
    """Keys for ``rank_members`` that put a stated head of the family first,
    then the head of the household."""
    keys = []
    family_head = person("is_benunit_head", period)
    if is_supplied_input(person, "is_benunit_head", period, family_head):
        keys.append(~np.asarray(family_head, dtype=bool))
    household_head = person("is_resolved_household_head", period)
    keys.append(~np.asarray(household_head, dtype=bool))
    return tuple(keys)
