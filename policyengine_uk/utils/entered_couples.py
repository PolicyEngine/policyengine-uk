"""Families entered as a couple: `is_married`, `is_couple` or `relation_type`."""

import numpy as np
from policyengine_core.periods import YEAR

from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.supplied_inputs import (
    supplied_input,
    supplied_input_periods,
)


COUPLE_INPUTS = ("is_couple", "relation_type")


def is_entered_as_couple(benunit, period, names=("is_married", *COUPLE_INPUTS)):
    """Whether each benefit unit is entered as a couple by one of ``names``.

    Only entries count. Without one, these variables are worked out from
    ``is_claimant_or_partner``, which reads this.
    """
    entered = np.zeros(benunit.count, dtype=bool)
    for name in names:
        value = supplied_input(benunit, name, period)
        if value is not None:
            if name == "relation_type":
                value = value == value.possible_values.COUPLE
            entered |= np.asarray(value, dtype=bool)
    return entered


def is_entered_as_single(benunit, period):
    """Whether each benefit unit's own entry says that it is not a couple.

    A "no" that core stored for a family that left the input out is no entry
    (``record_split_omissions``), and an entry of a couple wins.
    """
    entered = np.zeros(benunit.count, dtype=bool)
    for name in COUPLE_INPUTS:
        value = supplied_input(benunit, name, period)
        if value is not None:
            entered |= split_amount_rows(benunit, name, period, value)
    return entered & ~is_entered_as_couple(benunit, period)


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
    roles_read = False
    for name in COUPLE_INPUTS:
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
            roles_read = True
            missing &= benunit.sum(roles) >= 2
            value = value.copy()
            value[missing] = couple
            joined.append((name, period, value))
    if roles_read:
        # The caller can still change inputs: work the roles out again later.
        simulation._invalidate_all_caches()
    for name, period, value in joined:
        holder = benunit.get_holder(name)
        omissions = getattr(holder, "_split_omissions", None)
        holder.set_input(period, value, simulation.branch_name)
        if omissions:
            # The other families still left the input out.
            holder._split_omissions = omissions
