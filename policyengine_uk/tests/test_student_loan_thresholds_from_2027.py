"""Student loan repayment thresholds from 6 April 2027 (#3284).

SI 2009/470 Schedule 1A fixes the postgraduate (plan 3) threshold at £21,000.
Plans 1 and 5, and Scotland's plan 4 (SSI 2000/110 reg. 2), rise by the RPI
increase between the two Marches before the start of the previous tax year,
rounded up to the nearest £5: 4.1% (March 2025 to March 2026) for April 2027.

Everyone here has pay alone, so repays through payroll: a twelfth of the yearly
figure each month, cut to a whole pound (SI 2009/470 reg. 44(3)).
"""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.system import system

THRESHOLDS = system.parameters.gov.hmrc.student_loans.thresholds
RPI = system.parameters.gov.economic_assumptions.yoy_growth.obr.rpi


def repayments(year, *people, scenario=None, region="LONDON"):
    """Each (plan, employment income) is an adult; all share one household."""
    names = [f"adult_{i}" for i in range(len(people))]
    situation = {
        "people": {
            name: {
                "age": {year: 30},
                "employment_income": {year: income},
                "student_loan_plan": {year: plan},
            }
            for name, (plan, income) in zip(names, people)
        },
        "benunits": {name: {"members": [name]} for name in names},
        "households": {"home": {"members": names, "region": {year: region}}},
    }
    sim = Simulation(situation=situation, scenario=scenario)
    return sim.calculate("student_loan_repayment", year).tolist()


def test_postgraduate_threshold_never_moves():
    for year in range(2015, 2045):
        assert THRESHOLDS.postgraduate(f"{year}-04-30") == 21_000, year


def test_published_thresholds_for_2027_28():
    assert THRESHOLDS.plan_1("2027-04-30") == 28_005
    assert THRESHOLDS.plan_2("2027-04-30") == 29_385
    assert THRESHOLDS.plan_5("2027-04-30") == 26_025


def test_plan_4_threshold_for_2027_28_follows_the_regulation():
    """33,795 x 1.041 = 35,180.60, up to the nearest £5: 35,185."""
    assert THRESHOLDS.plan_4("2027-04-30") == 35_185


@pytest.mark.parametrize(
    "plan, first_rise",
    [("plan_1", 2028), ("plan_2", 2030), ("plan_4", 2028), ("plan_5", 2028)],
)
def test_later_thresholds_take_the_year_before_s_rpi_rounded_up(plan, first_rise):
    threshold = getattr(THRESHOLDS, plan)
    for year in range(first_rise, 2041):
        unrounded = threshold(f"{year - 1}-04-30") * (1 + RPI(f"{year - 1}-01-01"))
        value = threshold(f"{year}-04-30")
        assert value % 5 == 0
        # Up to £5 above. The index keeps five decimals, so an amount within a
        # few pence of a multiple of £5 can land one step either side.
        assert -0.5 < value - unrounded < 5.5, (plan, year)


def test_plan_2_stays_at_29_385_to_april_2030():
    """SI 2026/1175 reg. 2(3), then 29,385 x 1.0298 = 30,260.67, up to 30,265."""
    for year in (2026, 2027, 2028, 2029):
        assert THRESHOLDS.plan_2(f"{year}-04-30") == 29_385
    assert THRESHOLDS.plan_2("2030-04-30") == 30_265


@pytest.mark.parametrize("year", [2026, 2027, 2028])
def test_postgraduate_borrower_on_30_000(year):
    """6% x (30,000 - 21,000) = 540 in each year (was 485.57 in 2027-28)."""
    assert repayments(year, ("POSTGRADUATE", 30_000)) == pytest.approx([540], abs=0.01)


def test_two_families_in_one_home_in_2027_28():
    """9% of income above each plan's threshold.

    Plan 1: 0.09 x (30,000 - 28,005) = 179.55, so 12 x 14 = 168
    Plan 2: 0.09 x (30,000 - 29,385) = 55.35, so 12 x 4 = 48
    Plan 4: 0.09 x (40,000 - 35,185) = 433.35, so 12 x 36 = 432
    Plan 5: 0.09 x (30,000 - 26,025) = 357.75, so 12 x 29 = 348
    """
    amounts = repayments(
        2027,
        ("PLAN_1", 30_000),
        ("PLAN_2", 30_000),
        ("PLAN_4", 40_000),
        ("PLAN_5", 30_000),
    )
    assert amounts == pytest.approx([168, 48, 432, 348], abs=0.01)


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_plan_1_is_the_same_in_every_nation(region):
    amounts = repayments(2027, ("PLAN_1", 30_000), region=region)
    assert amounts == pytest.approx([168], abs=0.01)


def test_nothing_is_due_at_the_threshold_or_below():
    amounts = repayments(
        2027,
        ("PLAN_1", 28_005),
        ("PLAN_5", 26_025),
        ("PLAN_4", 35_185),
        ("POSTGRADUATE", 21_000),
        ("POSTGRADUATE", 0),
        ("PLAN_1", -5_000),
        ("PLAN_1", 28_405),
        ("POSTGRADUATE", 21_200),
    )
    # The last two are £400 and £200 over: £3 and £1 a month.
    assert amounts == pytest.approx([0, 0, 0, 0, 0, 0, 36, 12], abs=0.01)


def test_2026_27_is_unchanged():
    """0.09 x (30,000 - 26,900) = 279, £23.25 a month, and 0.09 x (30,000 -
    25,000) = 450, £37.50 a month."""
    amounts = repayments(2026, ("PLAN_1", 30_000), ("PLAN_5", 30_000))
    assert amounts == pytest.approx([276, 444], abs=0.01)


def test_a_reform_to_the_postgraduate_threshold():
    """6% x (30,000 - 25,000) = 300."""
    path = "gov.hmrc.student_loans.thresholds.postgraduate"
    reform = Scenario(parameter_changes={path: {2027: 25_000}})
    amounts = repayments(2027, ("POSTGRADUATE", 30_000), scenario=reform)
    assert amounts == pytest.approx([300], abs=0.01)
