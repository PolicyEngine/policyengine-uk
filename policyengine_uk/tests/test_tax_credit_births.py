"""SI 2002/2008 regs 7–9, continuing claims effective from birth."""

import numpy as np
import pytest
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.tests.test_ctc_family_element import child, situation
from policyengine_uk.variables.gov.dwp._tax_credit_periods import (
    birth_offsets,
    child_intervals,
)


def award(children, year=2024, hours=0, income=0, **inputs):
    facts = situation(
        children,
        year,
        {"weekly_hours": hours, "working_tax_credit_reported": 1},
        {"tax_credits_applicable_income": income, **inputs},
    )
    return Simulation(situation=facts)


@pytest.mark.parametrize(
    "year,expected",
    [(2016, 182 * 9.12), (2017, 182 * 7.62), (2024, 365 * 10.97 + 182 * 9.47)],
)
def test_october_birth(year, expected):
    children = child(year * 10000 + 1006, 0)
    if year == 2024:
        children["older"] = {"age": 8, "date_of_birth": 20160405}
    sim = award(children, year)
    assert sim.calculate("child_tax_credit", year)[0] == pytest.approx(
        expected, abs=0.001
    )


def test_family_without_members_beside_a_birth():
    facts = situation(child(20241006, 0), 2024, {"child_tax_credit_reported": 1}, {})
    facts["benunits"]["empty"] = {"members": []}
    sim = Simulation(situation=facts)
    # SI 2002/2008 reg 7: 182 days at £9.47 for the baby, none for nobody.
    assert sim.calculate("tax_credits", 2024).tolist() == pytest.approx(
        [1_723.5400, 0.0000], abs=0.001
    )
    starts = birth_offsets(
        sim.persons, period("2024"), sim.tax_benefit_system.parameters
    )
    ends = np.full(sim.persons.count, 365)
    steps = child_intervals(sim.populations["benunit"], period("2024"), starts, ends)
    # Every family's last step ends with the tax year, on any processor.
    assert [end.tolist() for _, end, _ in steps] == [[183, 365], [365, 365]]


@pytest.mark.parametrize(
    "dob,age,days",
    [
        (20240405, 0, 365),
        (20240406, 0, 365),
        (20240407, 0, 364),
        (20241005, 0, 183),
        (20241006, 0, 182),
        (20241007, -1, 181),
        (20250405, -1, 1),
        (20250406, -1, 0),
        (20250407, -1, 0),
    ],
)
def test_boundary(dob, age, days):
    sim = award(child(dob, age))
    assert sim.calculate("CTC_child_element", 2024)[0] == pytest.approx(
        9.47 * days, abs=0.001
    )
    paid = 9.47 * days if days >= 3 else 0
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(paid, abs=0.001)


@pytest.mark.parametrize(
    "facts,days",
    [
        ({}, 365),
        ({"date_of_birth": 0, "months_since_last_birthday": 6}, 365),
        ({"months_since_last_birthday": 1}, 212),
    ],
)
def test_entered_birthday(facts, days):
    sim = award({"baby": {"age": 0, **facts}})
    assert sim.calculate("CTC_child_element", 2024)[0] == pytest.approx(
        9.47 * days, abs=0.001
    )


@pytest.mark.parametrize("hours", [15.99, 16, 16.01, 29.99, 30, 30.01])
def test_worker(hours):
    sim = award(child(20241006, 0, childcare_expenses=5200), hours=hours)
    days = 365 if hours >= 30 else 182 if hours >= 16 else 0
    assert sim.calculate("WTC_basic_element", 2024)[0] == pytest.approx(
        6.68 * days, abs=0.001
    )
    # £100 a week x 52 x 70% x 182/365, rounded up.
    care = 1815.02 if hours >= 16 else 0
    assert sim.calculate("WTC_childcare_element", 2024)[0] == pytest.approx(
        care, abs=0.001
    )


@pytest.mark.parametrize("hours", [7.99, 8, 8.01])
@pytest.mark.parametrize("reverse", [False, True])
def test_joint_hours(hours, reverse):
    people = [
        ("partner", {"age": 35, "weekly_hours": hours}),
        ("baby", {"age": 0, "date_of_birth": 20241006}),
    ]
    sim = award(dict(people[::-1] if reverse else people), hours=16)
    expected = 182 * 6.68 if hours >= 8 else 0
    assert sim.calculate("WTC_basic_element", 2024)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize("penny", [-0.01, 0, 0.01])
@pytest.mark.parametrize("hours,threshold", [(0, 19995), (16, 7955)])
def test_threshold(hours, threshold, penny):
    sim = award(child(20241006, 0), hours=hours, income=threshold + penny)
    assert sim.calculate("tax_credits_reduction", 2024)[0] == 0


def test_uncarried_taper():
    # £30,000 extinguishes the older child's £9.47/day before the birth.
    # Afterwards income £14,958.90 less threshold £9,970.11, x 41%.
    sim = award({**child(20241006, 0), "older": {"age": 4}}, income=30000)
    assert sim.calculate("child_tax_credit", 2024)[0] == pytest.approx(
        182 * 18.94 - 2045.40, abs=0.001
    )


def test_twins_and_disability():
    sim = award(
        {
            "older": {"age": 4},
            "a": {"age": 0, "date_of_birth": 20241006},
            "b": {
                "age": 0,
                "date_of_birth": 20241006,
                "is_severely_disabled_for_benefits": True,
            },
        }
    )
    # No multiple-birth exception entered. Disability is separate from the limit.
    assert sim.calculate("CTC_maximum_rate", 2024)[0] == pytest.approx(
        (365 + 182) * 9.47 + 182 * 16.03, abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_leap_year_beside_undated_baby(reverse):
    facts = situation(child(20151006, 0), 2015)
    facts["people"]["other"] = {
        "age": {2015: 31},
        "child_tax_credit_reported": {2015: 1},
    }
    facts["people"]["baby"] = {"age": {2015: 0}}
    members = ["other", "baby"]
    facts["benunits"]["second"] = {"members": members, "would_claim_uc": {2015: False}}
    facts["households"]["second"] = {"members": members}
    if reverse:
        facts["people"] = dict(reversed(list(facts["people"].items())))
        facts["benunits"]["family"]["members"].reverse()
    sim = Simulation(situation=facts)
    assert sim.calculate("child_tax_credit", 2015) == pytest.approx(
        [183 * 9.09, 366 * 9.09], abs=0.001
    )


def test_working_parent_taper():
    sim = award(child(20241006, 0, childcare_expenses=5200), hours=16, income=9000)
    # Reg 7: £4,487.67 less £3,966.61, reduced at 41% rounded down.
    assert sim.calculate("working_tax_credit", 2024)[0] == pytest.approx(
        182 * (6.68 + 6.85) + 1815.02 - 213.63, abs=0.001
    )


@pytest.mark.parametrize("amount", [25.99, 26, 26.01])
def test_minimum_after_birth(amount):
    sim = award(child(20241006, 0), CTC_child_element=amount)
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(
        amount if amount >= 26 else 0, abs=0.001
    )
