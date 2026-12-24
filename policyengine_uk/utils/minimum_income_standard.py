"""Annualise the supported Minimum Income Standard research snapshot."""

import numpy as np

from policyengine_uk.model_api import WEEKS_IN_YEAR, select
from policyengine_uk.utils.parameters import uk_fiscal_year_period

_SUPPORTED_RESEARCH_YEAR = 2026


def minimum_income_standard_budget(household, period, parameters, basis: str):
    """Return the selected case's annualised AHC- or BHC-comparable net budget."""
    research_case = household("minimum_income_standard_research_case", period)
    cases = research_case.possible_values
    selected = research_case != cases.UNKNOWN
    if not np.any(selected):
        return household.empty_array()
    if period.start.year != _SUPPORTED_RESEARCH_YEAR:
        raise ValueError(
            "Minimum Income Standard research benchmarks do not support model "
            f"year {period.start.year}. They support only model year "
            f"{_SUPPORTED_RESEARCH_YEAR}, using April {_SUPPORTED_RESEARCH_YEAR} "
            "prices. Select UNKNOWN outside that year. A case selected for "
            f"{_SUPPORTED_RESEARCH_YEAR} stays selected in later years, so set "
            "UNKNOWN for each of them."
        )

    fiscal_start = uk_fiscal_year_period(period.start.year).start
    budgets = getattr(
        parameters(fiscal_start).household.minimum_income_standard,
        basis,
    )
    return (
        select(
            [
                research_case == cases.SINGLE_WORKING_AGE,
                research_case == cases.PENSIONER_COUPLE,
                research_case == cases.LONE_PARENT_TWO_CHILDREN,
                research_case == cases.COUPLE_TWO_CHILDREN,
            ],
            [
                budgets.SINGLE_WORKING_AGE,
                budgets.PENSIONER_COUPLE,
                budgets.LONE_PARENT_TWO_CHILDREN,
                budgets.COUPLE_TWO_CHILDREN,
            ],
            default=0,
        )
        * WEEKS_IN_YEAR
    )
