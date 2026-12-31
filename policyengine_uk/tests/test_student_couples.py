"""Student Support Regulations 2011, Schedule 4 and regulations 42 and 103."""

import pytest

from policyengine_uk.tests.test_grants_for_dependants_income import simulate
from policyengine_uk.tests.test_student_contribution_sharing import TRAVEL, students

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize("reverse", [False, True])
def test_unequal_parent_assessments(reverse):
    first = dict(age=40, is_parent=True, dividend_income=60_000)
    second = dict(age=38, is_parent=True)
    pair = (second, first) if reverse else (first, second)
    sim = students(2024, *pair, married=True, child={"age": 8})
    # Sch 4 paras 9 and 10. £1,963 - floor((£58,870 - £39,796) / £8.73) / 2.
    assert sim.calculate("parents_learning_allowance", 2024)[int(reverse)] == 871.0000


@pytest.mark.parametrize("reverse", [False, True])
def test_lodger_with_zero_parental_income(reverse):
    first = dict(TRAVEL, age=50, dividend_income=40_000, maintenance_loan_eligible=True)
    second = dict(
        age=49, employment_income_before_lsr=55_000, maintenance_loan_eligible=False
    )
    lodger = dict(
        age=20,
        maintenance_loan_eligible=True,
        maintenance_loan_living_arrangement="AWAY_OUTSIDE_LONDON",
        maintenance_loan_sponsor_income=0,
    )
    pair = (second, first) if reverse else (first, second)
    sim = students(2024, *pair, lodger, married=True)
    # £95,000 reaches the cap. £8,000 - £303 - £6,210.
    assert sim.calculate("travel_grant", 2024)[int(reverse)] == 1_487.0000


@pytest.mark.parametrize("reverse", [False, True])
def test_parent_living_with_grandparents(reverse):
    grandparents = [
        dict(age=60, is_parent=True, employment_income_before_lsr=30_000),
        dict(age=58, is_parent=True, employment_income_before_lsr=20_000),
    ]
    daughter = dict(
        age=30,
        is_parent=True,
        dividend_income=50_000,
        maintenance_loan_in_higher_education=True,
    )
    brother = dict(age=20, maintenance_loan_in_higher_education=True)
    members = grandparents + [daughter, {"age": 5}, brother]
    sim = simulate(
        2024, [(members[::-1] if reverse else members, {}, {}), ([{"age": 35}], {}, {})]
    )
    # Only the grandparents are a couple. £1,963 - 1,039 steps on £48,870.
    assert sim.calculate("parents_learning_allowance", 2024)[2] == 924.0000


@pytest.mark.parametrize("reverse", [False, True])
def test_student_child_cannot_absorb_contribution(reverse):
    first = dict(TRAVEL, age=50, is_parent=True, dividend_income=50_000)
    second = dict(TRAVEL, age=49, is_parent=True, employment_income_before_lsr=15_000)
    pair = (second, first) if reverse else (first, second)
    child = dict(age=20, maintenance_loan_in_higher_education=True)
    sim = students(2024, *pair, married=True, child=child)
    # Reg 42(1)(c) excludes the only child. Reg 103 leaves £7,697 - £1,039.
    assert sim.calculate("travel_grant", 2024)[int(reverse)] == 6_658.0000
    assert sim.calculate("parents_learning_allowance", 2024)[int(reverse)] == 0.0000
