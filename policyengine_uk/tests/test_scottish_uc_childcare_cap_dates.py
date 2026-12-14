"""Synthetic checks for the Scottish UC childcare deduction (SSI 2021/249)."""

import warnings

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils import dated_reforms

CHILDCARE = "gov.local_authorities.scotland.council_tax_reduction.working_age.childcare"
ONE = f"{CHILDCARE}.universal_credit_maximum_one_child"
TWO = f"{CHILDCARE}.universal_credit_maximum_two_or_more_children"
DEDUCTION = "council_tax_reduction_working_age_childcare_deduction"


def deductions(year, weekly_by_family, reform=None):
    """Run several Scottish families, each with one cost per child."""
    people, benunits, households = {}, {}, {}
    for i, costs in enumerate(weekly_by_family):
        parent = f"parent_{i}"
        members = [parent]
        people[parent] = {"age": {year: 35}}
        for j, weekly in enumerate(costs):
            child = f"child_{i}_{j}"
            members.append(child)
            people[child] = {
                "age": {year: 5 + j},
                "childcare_expenses": {year: weekly * 52},
            }
        benunits[f"family_{i}"] = {
            "members": members,
            "council_tax_reduction_working_age_has_universal_credit": {year: True},
            "uc_childcare_element": {year: sum(costs) * 52 * 0.85},
        }
        households[f"home_{i}"] = {
            "members": members,
            "country": {year: "SCOTLAND"},
            "region": {year: "SCOTLAND"},
        }
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform).calculate(DEDUCTION, year)


def deduction(weekly, reform=None):
    return deductions(2023, [(weekly,)], reform)[0]


# Hold the number of children fixed. Only the number with charges varies.
FAMILIES = [(600, 0), (300, 300), (0, 0)]


@pytest.mark.parametrize("year", [2015, 2020, 2021])
def test_backdating_preserves_the_previous_model_limits(year):
    # Check the model's backdating convention from its first year, 2015.
    assert deductions(year, FAMILIES) == pytest.approx(
        [175 * 52, 300 * 52, 0], abs=0.01
    )


def test_june_limits_depend_on_children_with_charges_in_each_family():
    one = (88 * 175 + 278 * 258) * 52 / 366
    two = (88 * 300 + 278 * 442) * 52 / 366
    assert deductions(2023, FAMILIES) == pytest.approx([one, two, 0], abs=0.01)


def test_weekly_charges_round_half_a_penny_up():
    # Reg 78(3) step 4. Half-even rounding would give £200.62.
    expected = (88 * 175 + 278 * 200.63) * 52 / 366
    assert deduction(200.625) == pytest.approx(expected, abs=0.01)


def test_projected_april_rates_limit_the_deduction():
    index = system.parameters.gov.benefit_uprating_cpi
    growth = index("2027-04-01") / index("2026-04-01")
    expected = [290 * growth * 52, 497 * growth * 52, 0]
    assert deductions(2027, FAMILIES) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "period, year, expected",
    [
        # A single New Year's Day falls in the preceding Scottish financial year.
        ("2025-01-01", 2024, (364 * 275 + 400) * 52 / 365),
        ("2025-01-01", 2025, 280 * 52),
        # A dated January start covers the last 90 days of the Scottish year.
        ("2025-01-01.2100-12-31", 2024, (275 * 275 + 90 * 400) * 52 / 365),
        # A bare year in a reform dict runs from 6 April through 5 April.
        ("2025", 2024, 275 * 52),
        ("2025", 2025, (5 * 280 + 360 * 400) * 52 / 365),
        ("2025", 2026, (5 * 400 + 360 * 290) * 52 / 365),
        # Specify both dates for a reform covering exactly one Scottish year.
        ("2025-04-01.2026-03-31", 2025, 400 * 52),
        ("2025-04-01.2026-03-31", 2026, 290 * 52),
    ],
)
def test_reform_dates_determine_which_days_use_the_changed_limit(
    period, year, expected
):
    actual = deductions(year, [(600,)], reform={ONE: {period: 400}})
    assert actual[0] == pytest.approx(expected, abs=0.01)


def test_parameters_read_by_date_exist_and_keep_calendar_dates():
    for path in dated_reforms.PARAMETERS_READ_BY_DATE:
        assert system.parameters.get_child(path).metadata["preserve_calendar_dates"]


@pytest.mark.parametrize(
    "year, expected",
    [
        (2024, [(334 * 275 + 31 * 400) * 52 / 365, (334 * 471 + 31 * 500) * 52 / 365]),
        (2025, [280 * 52, 479 * 52]),
    ],
)
def test_january_override_applies_only_to_that_month(year, expected):
    reform = {ONE: {"2025-01": 400}, TWO: {"2025-01": 500}}
    with warnings.catch_warnings():
        warnings.simplefilter("error", dated_reforms.ReformPeriodWarning)
        actual = deductions(year, [(600,), (300, 300)], reform=reform)
    assert actual == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "year, expected",
    [(2022, (275 * 175 + 90 * 400) * 52 / 365), (2023, 400 * 52)],
)
def test_scalar_reform_starts_on_new_years_day_2023(year, expected):
    actual = deductions(year, [(600,)], reform={ONE: 400})
    assert actual[0] == pytest.approx(expected, abs=0.01)


@settings(max_examples=8, deadline=None, derandomize=True)
@given(weekly=st.integers(0, 500))
@example(weekly=0)
@example(weekly=100)
@example(weekly=175)
@example(weekly=258)
def test_uniform_charges_cannot_exceed_cost_or_either_period_limit(weekly):
    # Reg 42(4)(a) and SSI 2023/197 reg 2(2)(a). A single average cap
    # would allow too much for a weekly cost between £175 and £258.
    expected = (88 * min(weekly, 175) + 278 * min(weekly, 258)) * 52 / 366
    actual = deduction(weekly)
    assert 0 <= actual <= weekly * 52 + 0.01
    assert actual == pytest.approx(expected, abs=0.01)


def test_bounded_reform_changes_only_july():
    # July has 31 days. The June rate resumes on 1 August.
    actual = deduction(400, reform={ONE: {"2023-07-01.2023-07-31": 200}})
    expected = (88 * 175 + 31 * 200 + 247 * 258) * 52 / 366
    assert actual == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "path, old, june, april, last",
    [(ONE, 175, 258, 275, 290), (TWO, 300, 442, 471, 497)],
)
def test_weekly_rates_keep_their_dates_through_projection(path, old, june, april, last):
    cap = system.parameters.get_child(path)
    assert cap("2023-06-27") == old
    assert cap("2023-06-28") == cap("2024-03-31") == june
    assert cap("2024-04-01") == april
    assert cap("2027-03-31") == last
    index = system.parameters.gov.benefit_uprating_cpi
    growth = index("2027-04-01") / index("2026-04-01")
    assert cap("2027-04-01") == pytest.approx(last * growth)
