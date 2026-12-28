"""Exact boundaries of the adjusted State Pension triple lock."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from policyengine_uk.parameters.gov.dwp.state_pension.triple_lock.create_triple_lock import (
    UpratingYear,
    uprating_rates,
)
from policyengine_uk.tests.test_triple_lock_statutory_inputs import (
    INPUTS,
    basic_state_pension_weekly,
    new_state_pension_weekly,
    parameters_under,
    uprating,
)


def test_guarantee_just_above_2_6_percent():
    # 1.027² × 1.032² / (1.033 × 1.030 × 1.029) - 1
    # = 593041427 / 22809285625, strictly above 26/1000.
    p = parameters_under(
        {
            f"{INPUTS}.awe_total_pay_may_july": {
                "2029": 0.027,
                "2030": 0.027,
                "2031": 0.032,
                "2032": 0.032,
            },
            f"{INPUTS}.cpi_september": {
                "2029": 0.033,
                "2030": 0.030,
                "2031": 0.029,
                "2032": 0.020,
            },
        }
    )
    assert [uprating(p, y) for y in range(2030, 2035)] == [
        0.033,
        0.030,
        0.029,
        0.027,
        0.030,
    ]
    # Apply each rise to £265.70 and £203.60, rounding to 5p each April.
    assert new_state_pension_weekly(p, 2033) == 298.75
    assert basic_state_pension_weekly(p, 2033) == 228.90
    assert p.gov.dwp.state_pension.category_d.amount("2033-06-01") == 137.05
    assert basic_state_pension_weekly(p, 2034) == 235.75


def adjusted(earnings, cpi=0):
    return UpratingYear(
        earnings=earnings,
        cpi=cpi,
        minimum_rate=0.025,
        include_earnings=False,
        earnings_path_guarantee=True,
    )


@pytest.mark.parametrize(
    "earnings, expected",
    [
        (0.025999999999, 0.026),
        (0.026, 0.026),
        (0.026000000001, 0.027),
    ],
)
def test_guarantee_at_a_tenth(earnings, expected):
    assert uprating_rates({2030: adjusted(earnings)}) == {2030: expected}


tenths = st.integers(-60, 150)


@settings(max_examples=300, deadline=None)
@given(st.lists(st.tuples(tenths, tenths), min_size=1, max_size=30))
def test_guarantee_matches_integer_products(series):
    # Both products have the same implicit denominator after each year.
    earnings = pension = 1
    years, expected = {}, {}
    for year, (e, c) in enumerate(series, 2030):
        years[year] = adjusted(e / 1000, c / 1000)
        earnings *= 1000 + e
        required_factor = (earnings + pension - 1) // pension
        factor = max(1025, 1000 + c, required_factor)
        pension *= factor
        expected[year] = (factor - 1000) / 1000
    assert uprating_rates(years) == expected
