"""Families entered as a couple: `is_married`, `is_couple` or `relation_type`."""

import numpy as np
from policyengine_core.periods import YEAR

from policyengine_uk.utils.supplied_inputs import (
    supplied_input,
    supplied_input_periods,
)


def is_entered_as_couple(benunit, period):
    """Whether each benefit unit is entered as a couple.

    Only entries count. Without one, these variables are worked out from
    ``is_claimant_or_partner``, which reads this.
    """
    entered = np.zeros(benunit.count, dtype=bool)
    for name in ("is_married", "is_couple", "relation_type"):
        value = supplied_input(benunit, name, period)
        if value is not None:
            if name == "relation_type":
                value = value == value.possible_values.COUPLE
            entered |= np.asarray(value, dtype=bool)
    return entered


def join_couple_entries(simulation):
    """Make the entries of a couple agree across a situation's families.

    Once one family enters ``is_couple`` or ``relation_type``, core stores the
    default, not a couple, for every family that left it out. One entered as a
    couple by another of the three would then have a claimant and partner in
    some rules and be single in others. Its stored value becomes a couple,
    where it has a claimant and partner. ``is_married`` stays as entered: a
    couple can be unmarried.
    """
    benunit = simulation.populations["benunit"]
    person = simulation.persons
    joined = []
    for name in ("is_couple", "relation_type"):
        for period in supplied_input_periods(benunit, name):
            if period.unit != YEAR or period.size != 1:
                continue
            value = supplied_input(benunit, name, period)
            is_enum = name == "relation_type"
            couple = value.possible_values.COUPLE.index if is_enum else True
            missing = is_entered_as_couple(benunit, period) & (
                np.asarray(value) != couple
            )
            if not missing.any():
                continue
            roles = person("is_claimant_or_partner", period)
            missing &= benunit.sum(roles) >= 2
            value = value.copy()
            value[missing] = couple
            joined.append((name, period, value))
    if joined:
        # The roles were read before the caller is done: work them out again.
        simulation._invalidate_all_caches()
        for name, period, value in joined:
            benunit.get_holder(name).set_input(period, value, simulation.branch_name)
