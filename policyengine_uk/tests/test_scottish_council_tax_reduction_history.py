"""Statutory dates in the raw Scottish Council Tax Reduction parameters."""

import pytest
from policyengine_core.parameters import ParameterNode

from policyengine_uk.tax_benefit_system import COUNTRY_DIR

PARAMETERS = (
    COUNTRY_DIR / "parameters/gov/local_authorities/scotland/council_tax_reduction"
)


@pytest.mark.parametrize(
    "date, expected",
    [
        ("2020-04-05", 17.10),
        ("2020-04-06", 37.10),
        ("2021-04-04", 37.10),
        ("2021-04-05", 17.10),
    ],
)
def test_raw_additional_earnings_disregard_dates(date, expected):
    """SSI 2020/108 regulations 1 and 2 set the exact start and end dates."""
    raw = ParameterNode(directory_path=str(PARAMETERS / "working_age"))
    assert raw.earnings_disregard.additional(date) == expected


@pytest.mark.parametrize(
    "date, expected",
    [
        ("2013-04-01", (163.50, 244.95, 145.40, 222.05)),
        ("2014-04-01", (165.15, 247.20, 148.35, 226.50)),
    ],
)
def test_raw_opening_pension_age_personal_allowances(date, expected):
    """SSI 2013/49 regulation 9 and SSI 2014/35 regulation 8 set the rates."""
    raw = ParameterNode(directory_path=str(PARAMETERS / "pensioners/applicable_amount"))
    rates = raw.personal_allowance(date)
    assert (
        rates.single,
        rates.couple,
        rates.single_under_65,
        rates.couple_under_65,
    ) == (expected)
