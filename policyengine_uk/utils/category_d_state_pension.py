"""Source selection for the bounded Category D financial assessment."""

import numpy as np


# This is a model capability limit, not the pension's statutory commencement.
ASSESSED_CATEGORY_D_YEAR = 2026


def assessed_category_d_mode(person, period):
    """Select complete assessed facts, refusing unverified rate years."""
    selected = person("state_pension_use_assessed_category_d", period)
    if period.start.year != ASSESSED_CATEGORY_D_YEAR and np.any(selected):
        raise ValueError(
            "Assessed Category D State Pension is supported only for model "
            "year 2026 (2026-27). Leave the assessed mode off for reported "
            "pensions in other years."
        )
    return selected
