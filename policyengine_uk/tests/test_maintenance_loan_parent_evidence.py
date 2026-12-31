"""England, Student Support Regulations 2011, Part 6 and Schedule 4."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_maintenance_loan_at_parents_home import (
    ARRANGEMENT,
    HOME,
    INCOME,
)


@pytest.fixture(params=[2024, 2025])
def year(request):
    return request.param


def assess(year, adults, *, separate=False, entered=False, baby=False, student=None):
    people = {str(i): adult for i, adult in enumerate(adults)}
    parents = list(people)
    people["student"] = dict(age=19, in_HE=True) | (student or {})
    if entered or separate:
        people["student"][ARRANGEMENT] = HOME
    if baby:
        people["baby"] = dict(age=1)
    units = [parents, list(people)[len(parents) :]] if separate else [list(people)]
    sim = Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in data.items()}
                for name, data in people.items()
            },
            "benunits": {str(i): {"members": unit} for i, unit in enumerate(units)},
            "households": {
                "home": {
                    "members": list(people),
                    "region": {year: "NORTH_WEST"},
                    "tenure_type": {year: "RENT_PRIVATELY"},
                }
            },
        }
    )
    return tuple(
        sim.calculate(key, year)[len(parents)] for key in ("maintenance_loan", INCOME)
    )


def standard(year, home=True):
    # Complete income steps on £50,000, categories A and D.
    if year == 2024:
        return 4993 if home else 6573
    return 8877 - 2500000 // 671 if home else 10544 - 2500000 // 664


@pytest.mark.parametrize("payment", [3600, 12000])
def test_pension_cannot_offset_other_parent(year, payment):
    adults = [
        dict(age=48, employment_income=50000),
        dict(age=46, personal_pension_contributions=payment),
    ]
    assert assess(year, adults, entered=True) == pytest.approx(
        (standard(year), 50000), abs=0.01
    )


@pytest.mark.parametrize("separate", [False, True])
@pytest.mark.parametrize(
    "older,younger,pay", [(62, 40, 20000), (40, 22, 30000), (70, 45, 12000)]
)
def test_ambiguous_adults_keep_main(year, separate, older, younger, pay):
    adults = [
        dict(age=older, employment_income=pay),
        dict(age=younger, employment_income=50000 - pay),
    ]
    expected = (
        (8610 if year == 2024 else 8877, 0)
        if separate
        else (standard(year, False), 50000)
    )
    assert assess(year, adults, separate=separate) == expected


@pytest.mark.parametrize("separate", [False, True])
@pytest.mark.parametrize(
    "gap,spread,flag,home",
    [
        (15, 5, False, True),
        (16, 5, False, True),
        (16, 15, True, True),
        (16, 16, True, False),
        (16, 17, True, False),
        (16, 17, False, True),
    ],
)
def test_age_evidence(year, separate, gap, spread, flag, home):
    adults = [
        dict(age=19 + gap + spread, employment_income=30000, is_parent=flag),
        dict(age=19 + gap, employment_income=20000),
    ]
    result = assess(year, adults, separate=separate)
    if home:
        assert result == pytest.approx((standard(year), 50000), abs=0.01)
    elif separate:
        # The flagged adult is a lone parent, and the other a grown child:
        # 8,610 - floor(5,000 / 6.91), and 8,877 - floor(5,000 / 6.71).
        assert result == (7887 if year == 2024 else 8132, 30000)
    else:
        assert result == (standard(year, False), 50000)


@pytest.mark.parametrize("age", [18, 19, 20])
def test_sixth_form_child(year, age):
    adults = [
        dict(age=45, employment_income=26000),
        dict(age=age, is_in_non_advanced_education=True),
    ]
    maximum, step = (8610, 691) if year == 2024 else (8877, 671)
    # Paragraph 3(3) has no age limit, so one of 20 without income counts too.
    income = 24870
    assert assess(year, adults, entered=True) == pytest.approx(
        (maximum - max(0, income - 25000) * 100 // step, income), abs=0.01
    )


def test_non_earner_gets_only_basic_pension_relief():
    # Finance Act 2004 s.190. Savings are taxable but not relevant earnings.
    adults = [
        dict(age=48, employment_income=43600),
        dict(
            age=46, savings_interest_income=10000, personal_pension_contributions=12000
        ),
    ]
    assert assess(2024, adults, entered=True) == pytest.approx((4993, 50000), abs=0.01)


@pytest.mark.parametrize("child_age", [9, 10])
def test_lone_parent_with_a_younger_child(child_age):
    adults = [dict(age=46, employment_income=46000), dict(age=child_age)]
    result = assess(2024, adults, student=dict(age=24))
    # A sibling reduces income by £1,130 under Schedule 4: 44,870 is 2,875
    # complete steps of £6.91.
    assert result == (8610 - 2875, 44870)


def test_an_unflagged_student_is_not_the_babys_parent():
    # 22 years younger than the lone adult, so a child of the family with a baby
    # brother or sister. Enter is_parent for the student's own baby.
    assert assess(
        2024, [dict(age=46, employment_income=46000)], baby=True, student=dict(age=24)
    ) == (8610 - 2875, 44870)


def test_entered_roles_resolve_widely_spaced_parents(year):
    adults = [
        dict(age=62, employment_income=20000, is_claimant_or_partner=True),
        dict(age=40, employment_income=30000, is_claimant_or_partner=True),
    ]
    assert assess(
        year, adults, student=dict(is_claimant_or_partner=False)
    ) == pytest.approx((standard(year), 50000), abs=0.01)


def test_entered_student_parent_with_annual_assessment():
    adults = [
        dict(age=48, employment_income=30000),
        dict(age=46, employment_income=20000),
    ]
    # Enter residence and independent income as well as care of the baby.
    assert assess(
        2024,
        adults,
        baby=True,
        entered=True,
        student=dict(is_parent=True, maintenance_loan_household_income=0),
    ) == pytest.approx((10158, 0), abs=0.01)


@pytest.mark.parametrize("quarters,award", [(3, 8610), (1, 9688)])
def test_annual_loan_for_mixed_residence(quarters, award):
    # Regulation 83. One quarter at home and two away outside London
    # give (£8,610 + 2 × £10,227) / 3 at the full rate.
    adults = [
        dict(age=48, employment_income=15000),
        dict(age=46, employment_income=10000),
    ]
    student = {} if quarters == 3 else dict(maintenance_loan=9688)
    assert assess(2024, adults, student=student) == pytest.approx(
        (award, 25000), abs=0.01
    )


def test_child_in_students_own_unit(year):
    adults = [dict(age=45, employment_income=45000)]
    assert assess(year, adults, separate=True, baby=True) == pytest.approx(
        (8610 if year == 2024 else 8877, 0), abs=0.01
    )


@pytest.mark.parametrize("separate", [False, True])
def test_a_couple_whose_younger_member_is_14_years_older(year, separate):
    adults = [
        dict(age=38, employment_income=30000),
        dict(age=33, employment_income=20000),
    ]
    result = assess(year, adults, separate=separate)
    # Separate units here explicitly enter residence with parents. Count the
    # couple's £50,000 in either case (Sch 4 para 3): £8,610 - floor(25,000 /
    # 6.91) in 2024 and £8,877 - floor(25,000 / 6.71) in 2025 (reg 80A).
    assert result == pytest.approx((standard(year), 50000), abs=0.01)
