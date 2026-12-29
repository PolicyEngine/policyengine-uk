"""Keep monthly entries and their April-to-March total on an annual input."""

import numpy as np
from policyengine_core.holders.helpers import (
    get_input_branch,
    get_stored_input,
    set_input_dispatch_by_period,
)
from policyengine_core.periods import MONTH


def fiscal_year(month):
    return month.last_year if month.start.month < 4 else month.this_year


def set_monthly_fact(holder, period, array):
    """Store each month once, including when an entry is replaced."""
    if period.unit != MONTH or period.size != 1:
        return set_input_dispatch_by_period(holder, period, array)

    branch = get_input_branch(holder)
    year = fiscal_year(period)
    holder._set(period, array, branch)
    entries = [
        get_stored_input(holder, source, branch)
        for source in holder.get_input_periods(branch)
        if source.unit == MONTH and fiscal_year(source) == year
    ]
    if holder.variable.value_type is bool:
        total = np.logical_or.reduce(entries)
    else:
        total = np.sum(entries, axis=0, dtype=float)
    holder._set(year, total, branch)
    # The UK annual fallback also looks for entries starting in the
    # calendar year. January to March have already been counted above.
    if (
        year != period.this_year
        and get_stored_input(holder, period.this_year, branch) is None
    ):
        holder._set(period.this_year, holder.default_array(), branch)
