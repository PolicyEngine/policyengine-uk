"""Education (Student Support) Regulations 2011, regulations 42, 47 and 103."""

import pytest

from policyengine_uk.tests.test_grants_for_dependants_income import STUDENT, simulate
from policyengine_uk.tests.test_maintenance_loan_care_leavers import calculate


@pytest.mark.parametrize("reverse", [False, True])
def test_entered_dependent_child(reverse):
    families = []
    for age, spouse, child, pay, earnings in (
        (42, 19, 20, 16_500, 0),
        (42, 19, 20, 0, 19_000),
        (39, 17, 19, 0, 0),
        (38, 59, 18, 8_000, 0),
    ):
        members = [
            dict(STUDENT, age=age),
            dict(age=spouse, employment_income=pay),
            dict(
                age=child,
                employment_income=earnings,
                is_dependent_child_for_student_support=True,
                lump_sum_income=19_000 if spouse == 17 else 0,
            ),
        ]
        families.append(
            (members[::-1] if reverse else members, {"is_married": True}, {})
        )
    sim = simulate(2026, families)
    first = slice(2 if reverse else 0, None, 3)
    # Reg 47 counts the child's £19,000 less £1,286 tax and £514.40 NI.
    assert sim.calculate("adult_dependants_grant", 2026)[first].tolist() == [
        0,
        0,
        0,
        3_545,
    ]
    assert sim.calculate("parents_learning_allowance", 2026)[first].tolist() == (
        pytest.approx([1_229, 879.20, 0, 2_024], abs=0.01)
    )


def test_prior_year_partner():
    families = [
        (
            [
                dict(STUDENT, maintenance_loan_care_leaver=True),
                dict(age=39, employment_income=now),
            ],
            {"is_married": True},
            {},
        )
        for now in (0, 15_000, 15_000, 15_000)
    ]
    sim = simulate(2026, families)
    sim.set_input("employment_income", 2024, [0, 20_000, 0, 0, 0, 15_000, 0, 0])
    # Only the second partner has corroborating evidence for nil prior pay.
    sim.set_input("age", 2024, [0, 37, 0, 37, 0, 37, 0, 0])
    assert sim.calculate("adult_dependants_grant", 2026)[::2].tolist() == [
        0,
        3_545,
        418,
        418,
    ]


def test_travel_after_adult_grant():
    homes = [
        [
            [dict(age=55, self_employment_income=loss)],
            [
                dict(
                    age=26,
                    maintenance_loan_in_higher_education=True,
                    maintenance_loan_care_leaver=True,
                    maintenance_loan_living_arrangement="AWAY_OUTSIDE_LONDON",
                    travel_grant_abroad_placement=True,
                    travel_grant_eligible_expenses=2_703,
                    adult_dependants_grant_has_other_adult_dependant=bool(interest),
                    savings_interest_income=interest,
                    employment_income=0 if interest else 80_000,
                )
            ],
        ]
        for interest in (0, 50_000)
        for loss in (-80_000, 0)
    ]
    # Schedule 4 para 9 gives 1,168 complete steps, all absorbed by ADG.
    assert calculate("maintenance_loan", 2025, homes)[1:4:2] == [10_544, 10_544]
    assert calculate("adult_dependants_grant", 2025, homes)[1::2] == [
        0,
        0,
        2_377,
        2_377,
    ]
    assert calculate("travel_grant", 2025, homes)[1::2] == [2_400] * 4


def childcare(year, age, partner, cost, **facts):
    members = [dict(STUDENT, age=age, childcare_grant_full_time_student=True, **facts)]
    if partner is not None:
        members.append(dict(age=29, employment_income=partner))
    members.append(dict(age=4, childcare_expenses=cost, tax_free_childcare=0))
    unit = dict(
        is_married=partner is not None, WTC_childcare_element=0, uc_childcare_element=0
    )
    sim = simulate(year, [(members, unit, {})])
    return [
        sim.calculate(name, year)[0]
        for name in (
            "adult_dependants_grant",
            "childcare_grant",
            "parents_learning_allowance",
        )
    ]


def test_excess_before_2019():
    # £11,527 exhausts £2,925 and £8,500, leaving £102 against £1,669.
    assert childcare(2018, 40, 20_000, 10_000) == [0, 0, 1_567]


def test_married_student_under_25():
    assert childcare(2018, 20, 9_000, 0) == [2_925 - 527, 0, 1_669]


def test_childcare_before_learning():
    # 2,700 complete steps above £39,796 after the £1,130 child deduction.
    assert childcare(
        2026, 40, None, 12_000, self_employment_income=64_500, loss_relief=45_000
    ) == [0, 10_200 - 2_700, 2_024]


@pytest.mark.parametrize(
    "year,one,two",
    [
        (2019, 18_531.11, 26_212.03),
        (2020, 18_786.43, 26_649.87),
        (2023, 19_549.79, 27_958.19),
        (2024, 19_795.23, 28_379.39),
        (2026, 20_107.23, 28_914.47),
    ],
)
def test_childcare_limits(year, one, two):
    families = []
    for count, limit in enumerate((one, two), 1):
        for delta in (-0.01, 0, 0.01):
            applicant = dict(
                STUDENT,
                childcare_grant_full_time_student=True,
                childcare_grant_household_income=limit + delta,
            )
            families.append(
                (
                    [applicant] + [{"age": 4}] * count,
                    dict(uc_childcare_element=0, WTC_childcare_element=0),
                    {},
                )
            )
    sim = simulate(year, families)
    assert sim.calculate("childcare_grant_eligible", year)[
        [0, 2, 4, 6, 9, 12]
    ].tolist() == [True, True, False, True, True, False]


def test_contribution_reaches_travel_after_protected_allowance():
    # Reg 103: £3,545 + £500 + (£2,024 - £50) absorbs £6,019.
    families = []
    for contribution in (6_018, 6_019, 6_020):
        applicant = dict(
            STUDENT,
            student_support_contribution=contribution,
            adult_dependants_grant_before_contribution=3_545,
            childcare_grant_before_contribution=500,
            parents_learning_allowance_before_contribution=2_024,
            travel_grant_abroad_placement=True,
            travel_grant_eligible_expenses=2_703,
        )
        families.append(([applicant, dict(age=4)], {}, {}))
    sim = simulate(2026, families)
    assert sim.calculate("travel_grant", 2026)[::2].tolist() == [2_400, 2_400, 2_399]


def test_prior_income_pence_and_override():
    # Reg 47(1AA) and (1B). A separate applicant has an approved
    # changed-income assessment that replaces the prior total.
    pay = [8_745.99, 8_746, 8_746.01, 15_835.97, 15_835.98, 15_835.99]
    families = [
        ([dict(STUDENT), dict(age=38, employment_income=17_000)], {}, {}) for _ in pay
    ]
    sim = simulate(2026, families)
    sim.set_input("employment_income", 2024, [x for p in pay for x in (0, p)])
    assert sim.calculate("adult_dependants_grant", 2026)[::2].tolist() == (
        pytest.approx([3_545, 3_545, 3_544.995, 0.015, 0.01, 0], abs=0.001)
    )
    applicant = dict(
        STUDENT,
        maintenance_loan_care_leaver=True,
        adult_dependants_grant_dependants_income=10_746,
    )
    overridden = simulate(2026, [([applicant, dict(age=38)], {}, {})])
    overridden.set_input("employment_income", 2024, [0, 20_000])
    assert overridden.calculate("adult_dependants_grant", 2026)[0] == 2_545


def test_historical_childcare_pence():
    # Reg 47(1), 2018/19: £8,473 + £2,925 before the first penny
    # falls on the £85 of covered charges.
    families = []
    for pay in (11_397.99, 11_398, 11_398.01, 11_482.99, 11_483, 11_483.01):
        members = [
            dict(STUDENT, childcare_grant_full_time_student=True),
            dict(age=39, employment_income=pay),
            dict(age=5, childcare_expenses=100, tax_free_childcare=0),
        ]
        unit = dict(is_married=True, WTC_childcare_element=0, uc_childcare_element=0)
        families.append((members, unit, {}))
    sim = simulate(2018, families)
    assert sim.calculate("childcare_grant", 2018)[::3].tolist() == pytest.approx(
        [85, 85, 84.99, 0.01, 0, 0], abs=0.001
    )


def test_prior_year_children_and_other_adults():
    families = [
        ([dict(STUDENT), dict(age=10, lump_sum_income=500)], {}, {}),
        (
            [
                dict(
                    STUDENT,
                    adult_dependants_grant_has_other_adult_dependant=True,
                    adult_dependants_grant_other_adult_income=300,
                ),
                dict(age=7),
            ],
            {},
            {},
        ),
    ]
    sim = simulate(2026, families)
    sim.set_input("student_support_child_net_income", 2024, [0, 16_000, 0, 0])
    sim.set_input("adult_dependants_grant_other_adult_income", 2024, [0, 0, 700, 0])
    assert sim.calculate("student_support_dependants_income", 2026)[::2].tolist() == [
        16_000,
        700,
    ]


def test_historical_disregards():
    families = []
    expected = []
    for couple, count, disregard in (
        (True, 0, 6_159),
        (True, 1, 8_473),
        (True, 2, 9_627),
        (False, 1, 9_627),
        (False, 2, 10_792),
    ):
        for delta in (-0.01, 0, 0.01):
            applicant = dict(
                STUDENT,
                adult_dependants_grant_has_other_adult_dependant=not couple,
                student_support_dependants_income=disregard + delta,
            )
            members = [applicant] + ([dict(age=38)] if couple else [])
            members += [dict(age=5)] * count
            families.append((members, dict(is_married=couple), {}))
            expected.extend([2_757 - max(0, delta)] + [0] * (len(members) - 1))
    sim = simulate(2016, families)
    assert sim.calculate("adult_dependants_grant", 2016).tolist() == pytest.approx(
        expected, abs=0.001
    )
