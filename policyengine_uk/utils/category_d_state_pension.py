"""Source selection for the bounded Category D financial assessment."""

import numpy as np


# This is a model capability limit, not the pension's statutory commencement.
ASSESSED_CATEGORY_D_FIRST_YEAR = 2026


def assessed_category_d_mode(person, period):
    """Select complete assessed facts from the first supported model year."""
    selected = person("state_pension_use_assessed_category_d", period)
    if period.start.year < ASSESSED_CATEGORY_D_FIRST_YEAR and np.any(selected):
        raise ValueError(
            "Assessed Category D State Pension is supported from model "
            "year 2026 (2026-27). Leave the assessed mode off for reported "
            "pensions in earlier years."
        )
    return selected
