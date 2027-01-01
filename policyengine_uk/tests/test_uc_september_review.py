"""Assessment periods at the September boundary, using entered situations."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_uc_september_repair import families


def test_reformed_awards():
    cases = [(27000, [(age, False, 0)], 0, "LONDON") for age in (15, 16)]
    reform = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 0.21}}
    sim = families(2026, cases, reform=reform)
    # 21% of 14430. UC = 9321.36 - 55% of (22815.30 - 8520).
    # The older child's family gets 5/12 of that unrounded annual award.
    assert sim.calculate("income_tax", 2026)[::2] == pytest.approx(
        [3030.3000, 3030.3000], abs=0.001
    )
    assert sim.calculate("universal_credit", 2026) == pytest.approx(
        [1458.9450, 607.8938], abs=0.001
    )


def home(
    year,
    pay,
    *,
    region="WALES",
    age=16,
    care=0,
    pension=0,
    periods=0,
    pupil=True,
    sibling=False,
    birthday=None,
):
    parent = {
        "age": {year: 57 if pension else 35},
        "employment_income": {year: pay},
        "private_pension_income": {year: pension},
        "student_loan_counted_for_benefits": {year: 10000 if periods else 0},
        "uc_student_income_assessment_periods": {year: periods or 9},
    }
    child = {
        "age": {year: age},
        "current_education": {year: "UPPER_SECONDARY" if pupil else "NOT_IN_EDUCATION"},
        "childcare_expenses": {year: care},
    }
    if birthday:
        child["date_of_birth"] = {year: birthday}
    people = {"parent": parent, "child": child}
    if sibling:
        people["younger"] = {"age": {year: 2}}
    unit = {
        "members": list(people),
        "would_claim_uc": {year: True},
        "uc_has_deduction": {year: False},
    }
    household = {"members": list(people), "region": {year: region}}
    return Simulation(
        situation={
            "people": people,
            "benunits": {"unit": unit},
            "households": {"home": household},
        }
    )


@pytest.mark.parametrize("pension, expected", [(1580, 163.9800), (1634.65, 0.0300)])
def test_june_limit(pension, expected):
    # April and May exhausted. June to August pay 683.74 + 950.92 less pension.
    sim = home(2023, 6000, care=20000, pension=12 * pension)
    assert sim.calculate("universal_credit", 2023)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize("age", [15, 16])
@pytest.mark.parametrize("periods, expected", [(5, 4338.0500), (9, 1822.0200)])
def test_continuing_pupil(age, periods, expected):
    # September and six ordinary months, or just three ordinary months.
    # 694.01 + 6 * 607.34 or 3 * 607.34.
    sim = home(2021, 0, age=age, periods=periods)
    assert sim.calculate("universal_credit", 2021)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize("pension", [13403.28, 13403.39, 13403.40, 13403.41])
def test_scottish_exhaustion(pension):
    # 400.14 + 339 + 292.81 + 85 = 1116.95. Only 1116.94 leaves a penny.
    sim = home(
        2025,
        6000,
        region="SCOTLAND",
        pension=pension,
        care=1200,
        pupil=False,
        sibling=True,
    )
    paid = pension == 13403.28
    for name, amount in [
        ("universal_credit", 0.0500),
        ("scottish_child_payment", 1411.8000),
        ("best_start_foods", 280.8000),
    ]:
        assert sim.calculate(name, 2025).sum() == pytest.approx(
            amount if paid else 0.0000, abs=0.001
        )


@pytest.mark.parametrize(
    "age, uc, energy", [(15, 5583.7800, 200.0000), (16, 2543.2500, 0.0000)]
)
def test_december_energy_payment(age, uc, energy):
    # Only the younger child keeps the award through 13 December.
    sim = home(2021, 27000, region="NORTHERN_IRELAND", age=age, care=20000)
    assert sim.calculate("universal_credit", 2021)[0] == pytest.approx(uc, abs=0.001)
    assert sim.calculate("num_uc_award_months", 2021)[0] == (12 if age == 15 else 5)
    assert sim.calculate("northern_ireland_energy_payment", 2021)[0] == energy


@pytest.mark.parametrize(
    "birthday, expected",
    [
        (None, 3376.7000),
        (20090406, 3376.7000),
        (20090831, 3376.7000),
        (20090901, 8104.0800),
    ],
)
def test_birthday(birthday, expected):
    # Five or twelve payments of 675.34.
    sim = home(2025, 9600, pupil=False, birthday=birthday)
    assert sim.calculate("universal_credit", 2025)[0] == pytest.approx(
        expected, abs=0.001
    )


def test_even_charges():
    # 8104.08 + 5 * 500 * 85%.
    sim = home(2025, 9600, care=6000)
    assert sim.calculate("universal_credit", 2025)[0] == pytest.approx(
        10229.0800, abs=0.001
    )
