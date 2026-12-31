"""Families entered as a couple: `is_married`, `is_couple` or `relation_type`."""

import warnings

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


def _warn_two_singles(simulation, periods, role_counts):
    """Check only a situation's own entries, in chronological order."""
    benunit = simulation.populations["benunit"]
    probe = None
    for period in sorted(periods, key=lambda p: p.start):
        single = is_entered_as_single(benunit, period)
        if not single.any():
            continue
        year = period.this_year
        # Core stores a monthly entry as a year starting in that month.
        if period != year:
            single &= ~is_entered_as_couple(benunit, year)
        for when in {period, year}:
            roles = supplied_input(simulation.persons, "is_claimant_or_partner", when)
            if roles is None:
                continue
            supplied = split_amount_rows(
                simulation.persons, "is_claimant_or_partner", when, roles
            )
            single &= benunit.any(~supplied)
        if not single.any():
            continue
        if period not in role_counts:
            # Keep calculations made solely for the warning off the caller's
            # simulation, including any values its inputs would carry forward.
            if probe is None:
                probe = simulation.clone(clone_tax_benefit_system=False)
            role_counts[period] = benunit.sum(
                probe.persons("is_claimant_or_partner", period)
            )
        conflicts = np.flatnonzero(single & (role_counts[period] >= 2))
        if conflicts.size:
            warnings.warn(
                f"Benefit unit {benunit.ids[conflicts[0]]!r} in {year} was entered "
                "as single, but the model found a claimant and a partner. "
                "If they are single, put the second adult in a benefit unit "
                "of their own in the same household.",
                stacklevel=4,
            )
            return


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
    periods = set()
    role_counts = {}
    for name in COUPLE_INPUTS:
        for period in supplied_input_periods(benunit, name):
            if period.unit != YEAR or period.size != 1:
                continue
            periods.add(period)
            value = supplied_input(benunit, name, period)
            is_enum = name == "relation_type"
            couple = value.possible_values.COUPLE.index if is_enum else True
            missing = is_entered_as_couple(benunit, period) & (
                np.asarray(value) != couple
            )
            if not missing.any():
                continue
            if period not in role_counts:
                role_counts[period] = benunit.sum(
                    person("is_claimant_or_partner", period)
                )
            missing &= role_counts[period] >= 2
            value = value.copy()
            value[missing] = couple
            joined.append((name, period, value))
    roles_read = bool(role_counts)
    _warn_two_singles(simulation, periods, role_counts)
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
