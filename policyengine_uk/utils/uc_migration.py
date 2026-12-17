"""Qualifying claims for the transitional element under SI 2014/1230.

Regulations 48 and 50 cover the claim. Regulation 52(1) sets the amount
comparison for the transitional element.
"""

import pandas as pd

MIGRATION_FLAG = "uc_qualifying_migration_claim"


def check_migration_flags(period, values):
    """Check flags before a boolean cast can turn missing values or text into True."""
    if pd.api.types.is_scalar(values):
        values = [values]
    # Preserve each value's type, even in a list mixing booleans and text.
    flags = pd.Series(values, dtype=object)
    if flags.empty:
        raise ValueError(f"{MIGRATION_FLAG} for {period} has no rows.")
    invalid = flags.index[~flags.isin([0, 1])]
    if len(invalid):
        raise ValueError(
            f"{MIGRATION_FLAG} for {period} requires booleans or the numbers "
            f"0 and 1. Invalid values in rows {invalid.tolist()}."
        )


def check_migration_situation(situation, default_period):
    """A benefit unit can omit the flag. Check only the periods it supplies."""
    units = situation.get("benunits")
    if not isinstance(units, dict):
        return
    by_period = {}
    for row, unit in enumerate(units.values()):
        if not isinstance(unit, dict) or MIGRATION_FLAG not in unit:
            continue
        flags = unit[MIGRATION_FLAG]
        if not isinstance(flags, dict):
            flags = {default_period: flags}
        for period, flag in flags.items():
            by_period.setdefault(period, {})[row] = flag
    for period, rows in by_period.items():
        check_migration_flags(period, rows)
