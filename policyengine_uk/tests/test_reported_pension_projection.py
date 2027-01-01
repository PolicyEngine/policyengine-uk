"""Annual reports entered through the household API."""

import warnings

import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.state_pension import StatePensionSplitIgnoredWarning

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def homes(*people):
    rows = {str(i): person for i, person in enumerate(people)}
    groups = {key: {"members": [key]} for key in rows}
    return Simulation(
        situation={"people": rows, "benunits": groups, "households": groups}
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("third", [False, True])
@pytest.mark.parametrize("year,total", [(2026, 7286.50), (2026, 9000), (2027, 7286.50)])
def test_independent_reports(reverse, third, year, total):
    first = {
        "age": {2025: 70},
        "state_pension_reported": {2025: 7286.50},
        "state_pension_flat_share": {2025: 0.5},
        "state_pension_addon_weekly_base": {2025: 25},
        "state_pension_split_type": {2025: "NEW"},
    }
    people = [first, {**first, "state_pension_reported": {2025: 7286.50, year: total}}]
    # Inherited deferral pension (s9, art 6(3)(a)) plus half the new rate.
    # 250.70 / 2 + 25 * 1.038 * 1.035 in 2027.
    weekly = 146.6000 if year == 2026 else 152.20825
    if reverse:
        people.reverse()
    if third:
        people.append({"age": {2025: 70}})
    with warnings.catch_warnings():
        warnings.simplefilter("error", StatePensionSplitIgnoredWarning)
        amounts = homes(*people).calculate("state_pension", year)
    assert amounts[int(reverse)] / 52 == pytest.approx(weekly, abs=0.001)
    assert amounts[int(not reverse)] == pytest.approx(total, abs=0.001)
    if third:
        assert amounts[2] == 0


@pytest.mark.parametrize(
    "year,age,share,addon,weekly",
    [
        (2024, 78, 0, 50, 50.8500),  # Article 4, 1.7%.
        (2015, 78, 0, 100, 100.0000),  # No price increase.
        (2025, 71, 1, 0, 241.3000),  # Article 6, full new rate.
    ],
)
def test_split_with_later_age(year, age, share, addon, weekly):
    person = {
        "age": {year + 1: age},
        "state_pension_reported": {year: (230.25 * share + addon) * 52},
        "state_pension_flat_share": {year: share},
        "state_pension_addon_weekly_base": {year: addon},
        "state_pension_split_type": {year: "NEW" if share else "BASIC"},
    }
    if share:
        person["date_of_birth"] = {year: 19550601}
    pension = homes(person).calculate("state_pension", year + 1)[0]
    assert pension / 52 == pytest.approx(weekly, abs=0.001)


@pytest.mark.parametrize("report,annual", [(9188.40, 9627.8000), (273, 285.4511)])
def test_earlier_age(report, annual):
    # Section 79: (report - 13) * 184.90 / 176.45 + 13.
    sim = homes({"age": {2024: 80}, "state_pension_reported": {2025: report}})
    assert sim.calculate("state_pension", 2026)[0] == pytest.approx(annual, abs=0.001)


def test_replace_missing_age():
    sim = homes(
        {"age": {2026: 80}, "state_pension_reported": {2025: 273}},
        {"age": {2025: 80}, "state_pension_reported": {2025: 273}},
    )
    sim.set_input("age", 2025, [80, 80])
    assert sim.calculate("state_pension", 2026).tolist() == pytest.approx(
        [285.4511, 285.4511], abs=0.001
    )


@pytest.mark.parametrize(
    "weeks,annual",
    [
        ({2015: 400}, 10987.6000),  # (119.30 + 400 * 0.23) * 52
        ({2015: 521}, 12434.7600),  # (119.30 + 521 * 0.23) * 52
        ({2016: 400}, 11195.6000),  # Claim at 119.30 gives 24p per week.
        ({2015: 400, 2016: 400}, 11195.6000),
    ],
)
def test_claim_year(weeks, annual):
    sim = homes(
        {
            "age": {2015: 75},
            "state_pension_reported": {2015: 6029.40},
            "state_pension_weeks_deferred": weeks,
        }
    )
    assert sim.calculate("state_pension", 2016)[0] == pytest.approx(annual, abs=0.001)


def test_new_pension_after_deferral():
    sim = homes(
        {
            "age": {2025: 70},
            "state_pension_reported": {2025: 11973},
            "state_pension_weeks_deferred": {2025: 52},
        }
    )
    # £13.30 * 1.038 rounds to £13.81. Tax at 20% above £12,570, plus £120.
    net = sim.calculate("household_net_income", 2026)[0]
    assert net == pytest.approx(13246.5760, abs=0.001)


@pytest.mark.parametrize(
    "year,report,weeks,weekly",
    [
        (2015, 6029.40, 336, 196.5800),  # 119.30 + 336 * 0.23
        (2020, 6981.00, 500, 273.2750),  # 137.60 + 500 * 0.27 * 1.005
    ],
)
def test_basic_increments_follow_prices(year, report, weeks, weekly):
    # Schedule 5 rounds the increment at claim. The 2021 price rise
    # in SI 2021/162 is 0.5%.
    sim = homes(
        {
            "age": {year: 75},
            "state_pension_reported": {year: report},
            "state_pension_weeks_deferred": {year: weeks},
        }
    )
    amount = sim.calculate("state_pension", year + 1)[0]
    assert amount / 52 == pytest.approx(weekly, abs=0.001)
