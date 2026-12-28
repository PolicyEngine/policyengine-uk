"""Rank a family's or household's members without using the order they are listed.

``person.get_rank`` leaves members with equal criteria in the order they were
entered. Folding a tie-break into its one criterion, such as
``-income - age * 1e-6``, loses the tie-break in 32-bit rounding.
"""

import numpy as np

# The member who comes first when every other fact is the same.
HEADS = {
    "benunit": "is_benunit_head",
    "household": "is_resolved_household_head",
}


def rank_members(person, period, condition, *keys, group="benunit"):
    """Each member's rank, from 0, among their ``group``'s members who meet
    ``condition``, and -1 for everyone else.

    The lowest value of the first key comes first. A tie goes to the next key,
    each compared exactly, and then to the head of the group. Only members
    alike in all of that rank in the order they are listed.
    """
    condition = np.asarray(condition, dtype=bool)
    groups = person.simulation.populations[group].members_entity_id
    not_head = ~np.asarray(person(HEADS[group], period), dtype=bool)
    rows = np.flatnonzero(condition)
    # np.lexsort sorts by its last key first, and is stable.
    by = [np.asarray(key)[rows] for key in (groups, *keys, not_head)]
    order = np.lexsort(by[::-1])
    ordered_groups = by[0][order]
    starts = np.searchsorted(ordered_groups, ordered_groups, side="left")
    rank = np.full(person.count, -1)
    rank[rows[order]] = np.arange(len(rows)) - starts
    return rank
