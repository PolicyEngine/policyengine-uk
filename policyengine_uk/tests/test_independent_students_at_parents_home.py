"""Education (Student Support) Regulations 2011, Schedule 4 paragraphs 2 to 4.

2024/25 at home: £8,610, or £10,158 for a student with a child. Away: £10,227
less £1 for each £6.84 of income over £25,000.
"""

import pytest

from policyengine_uk.tests.test_maintenance_loan_at_parents_home import (
    HOME,
    both_parents,
    family,
    person,
)

SELF = "maintenance_loan_self_supported"
# The model holds the Parents' Learning Allowance from 2025/26, and uses that rate
# for earlier years. Regulation 46(2) gives £1,963 for 2024/25.
ALLOWANCE = 2024


def loan(sim, index):
    return sim.calculate("maintenance_loan", 2024)[index]


@pytest.mark.parametrize("age", [20, 24, 25, 26])
@pytest.mark.parametrize("pay", [0, 5000, 30000])
def test_student_parent_with_grandparents(age, pay):
    sim = family(
        dict(
            grandfather=person(50, 28000),
            grandmother=person(48),
            student=person(age, pay, in_HE=True, is_parent=True),
            baby=person(1),
        )
    )
    assert loan(sim, 2) == pytest.approx(10158, abs=0.01)


@pytest.mark.parametrize("pay", [0, 5000, 30000])
def test_self_supported_with_pay_in_parents_unit(pay):
    parents = dict(father=person(48, 30000), mother=person(46))
    student = person(23, pay, in_HE=True, **{SELF: True})
    assert loan(family(dict(**parents, student=student)), 2) == pytest.approx(
        8610, abs=0.01
    )


@pytest.mark.parametrize(
    "units,index,expected",
    [
        # The parents' 50,000. The student's 6,000 of pay is out, and 300 of
        # pension contributions can't come off the parents' income.
        (
            [
                dict(
                    f=person(48, 30000),
                    m=person(46, 20000),
                    s=person(20, 6000, in_HE=True, personal_pension_contributions=300),
                )
            ],
            2,
            4993,
        ),
        # Nobody has entered where the student lives, and the home is rented.
        (
            [
                dict(f=person(60, 50000)),
                dict(
                    s=person(
                        20,
                        in_HE=True,
                        savings_interest_income=30000,
                        personal_pension_contributions=3600,
                    )
                ),
            ],
            1,
            10227 - 500000 // 684,
        ),
    ],
)
def test_pension_does_not_reduce_an_incomplete_total(units, index, expected):
    sim = family(*units, tenure="RENT_PRIVATELY")
    assert loan(sim, index) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("own_unit", [True, False])
@pytest.mark.parametrize(
    "brother",
    [
        person(19, in_HE=True),
        person(19, 3000, in_HE=True),
        person(22),
    ],
)
def test_supported_older_brother(brother, own_unit):
    mother = person(48, 26000)
    student = person(20, in_HE=True, maintenance_loan_living_arrangement=HOME)
    units = (
        [dict(mother=mother), dict(brother=brother), dict(student=student)]
        if own_unit
        else [dict(mother=mother, brother=brother), dict(student=student)]
    )
    # Paragraph 3(3) has no age limit: 26,000 - 1,130 is under 25,000.
    assert loan(family(*units, tenure="RENT_PRIVATELY"), 2) == pytest.approx(
        8610, abs=0.01
    )


def test_working_brother_does_not_count():
    sim = family(
        dict(mother=person(48, 26000)),
        dict(brother=person(22, 20000)),
        dict(student=person(20, in_HE=True, maintenance_loan_living_arrangement=HOME)),
        tenure="RENT_PRIVATELY",
    )
    # £1,000 over 25,000 holds 144 complete steps of £6.91.
    assert loan(sim, 2) == pytest.approx(8610 - 144, abs=0.01)


def test_pay_does_not_count_beside_a_loss():
    # Paragraph 4(1)(a) leaves out the pay, so £50,000 is left.
    sim = family(both_parents(8000, trading_loss=8000))
    assert loan(sim, 2) == pytest.approx(4993, abs=0.01)


@pytest.mark.parametrize("entered", [True, False])
def test_much_younger_child_is_a_sibling_unless_the_student_is_flagged(entered):
    members = both_parents()
    if entered:
        for name in ("father", "mother"):
            members[name]["is_parent"] = {2024: True}
    sim = family(dict(**members, child=person(1)))
    # 50,000 - 1,130: 8,610 - floor(23,870 / 6.91)
    assert loan(sim, 2) == pytest.approx(5156, abs=0.01)


def test_childcare_grant_keeps_out_a_siblings_costs():
    members = both_parents()
    members["student"] = person(
        20, in_HE=True, is_parent=True, childcare_grant_full_time_student=True
    )
    sim = family(
        dict(
            **members,
            baby=person(1, childcare_expenses=1000),
            sibling=person(8, childcare_expenses=6000),
        )
    )
    assert sim.calculate("childcare_grant", 2024)[2] == 0


def grants(*children, pay=0, age=34):
    """The student's Parents' Learning Allowance and Childcare Grant, 2024/25."""
    sim = family(
        dict(
            grandfather=person(58, 50000),
            grandmother=person(56),
            student=person(
                age,
                pay,
                in_HE=True,
                is_parent=True,
                childcare_grant_full_time_student=True,
            ),
            **{f"child{i}": child for i, child in enumerate(children)},
        )
    )
    return [
        sim.calculate(name, 2024)[2]
        for name in ("parents_learning_allowance", "childcare_grant")
    ]


def test_grants_leave_out_the_grandparents_income():
    # Regulation 47 counts the child's income alone, which is nil: the whole
    # allowance and 85% of £4,000. The student's own pay doesn't count either.
    # With so much pay the family gets Tax-Free Childcare, which rules out the
    # Childcare Grant.
    child = person(4, childcare_expenses=4000)
    assert grants(child) == [ALLOWANCE, 3400]
    assert grants(child, pay=30000) == [ALLOWANCE, 0]


@pytest.mark.parametrize("age", [14, 16, 18, 20, 21, 23])
def test_another_child_of_any_age_keeps_the_childcare_test(age):
    # The £6,000 can be for the student's brother of 8, and not for the student's
    # own child. Either way the allowance is due for a dependent child.
    brother = person(8, childcare_expenses=6000)
    assert grants(person(age), brother, age=38) == [ALLOWANCE, 0]


def test_a_grown_dependants_net_income_reduces_the_allowance():
    # A dependent aged 20 has £20,000 - 28% of £7,430 = £17,919.60.
    # At the model's rates £2,024 - (£17,919.60 - £14,910) / 2 = £519.20.
    child = person(4, childcare_expenses=4000)
    assert grants(child, person(20, 20000), age=38) == pytest.approx(
        [519.20, 0], abs=0.01
    )
    # A brother of 24 is too old to be the student's child.
    assert grants(child, person(24, 20000), age=38) == [ALLOWANCE, 3400]


@pytest.mark.parametrize(
    "interest,allowance,childcare", [(0, ALLOWANCE, 3400), (30000, 0, 0)]
)
def test_a_childs_own_income_keeps_both_tests(interest, allowance, childcare):
    # Even £24,000 after tax at 20% is over both limits of 2024/25, £18,835.98
    # and £19,795.23.
    child = person(4, childcare_expenses=4000, savings_interest_income=interest)
    assert grants(child) == [allowance, childcare]


def young_family(partner=None, student_age=30, **student):
    """A student, their child of 2 and, if given, a partner."""
    members = dict(
        student=person(
            student_age,
            in_HE=True,
            is_parent=True,
            childcare_grant_full_time_student=True,
            **student,
        )
    )
    if partner:
        members["partner"] = partner
    members["child"] = person(2, childcare_expenses=4000)
    return members


@pytest.mark.parametrize(
    "grandparents",
    [
        dict(
            grandfather=person(66, private_pension_income=9000), grandmother=person(64)
        ),
        dict(grandfather=person(75, private_pension_income=9000)),
    ],
)
@pytest.mark.parametrize(
    "partner,income,expected",
    [
        # Paragraph 3(2)(b): the partner's 45,000 less 1,130 for the child.
        # Regulation 80B: 10,158 - floor(17,875 / 4.323) - floor(995 / 6.91).
        (person(32, 45000, is_parent=True), 43870, [5881, 0, 0]),
        # Without a partner nothing counts, and both grants are whole.
        (None, 0, [10158, ALLOWANCE, 3400]),
    ],
)
def test_partner_counts_beside_the_grandparents(
    grandparents, partner, income, expected
):
    members = young_family(partner)
    sim = family(grandparents | members)
    index = len(grandparents)
    assert sim.calculate("maintenance_loan_household_income", 2024)[index] == income
    assert [
        sim.calculate(name, 2024)[index]
        for name in (
            "maintenance_loan",
            "parents_learning_allowance",
            "childcare_grant",
        )
    ] == expected


def test_an_unmarried_partner_beside_the_grandparents():
    # Under 25 only a spouse or civil partner counts. The entry is for the young
    # couple, whom is_claimant_or_partner takes for the couple of the family.
    grandparents = dict(
        grandfather=person(66, private_pension_income=9000), grandmother=person(64)
    )
    members = young_family(person(24, 45000, is_parent=True), student_age=22)
    sim = family(grandparents | members, married=[False])
    assert sim.calculate("maintenance_loan_household_income", 2024)[2] == 0
    assert loan(sim, 2) == 10158


def test_partner_counts_in_a_family_of_their_own():
    sim = family(
        dict(
            grandfather=person(66, private_pension_income=9000), grandmother=person(64)
        ),
        young_family(person(32, 45000, is_parent=True)),
    )
    # Away: 11,658 - floor(17,875 / 4.42) - floor(995 / 6.84).
    assert loan(sim, 2) == 11658 - 4044 - 145
    assert sim.calculate("parents_learning_allowance", 2024)[2] == 0
    assert sim.calculate("childcare_grant", 2024)[2] == 0


def test_a_sister_with_a_child_is_no_partner():
    members = dict(
        father=person(58, 30000, is_claimant_or_partner=True),
        mother=person(56, 20000, is_claimant_or_partner=True),
        sister=person(30, 45000, is_parent=True, is_claimant_or_partner=False),
        nephew=person(2, is_claimant_or_partner=False),
        student=person(26, in_HE=True, is_claimant_or_partner=False),
    )
    sim = family(members)
    # A student of 26 without a partner is assessed on their own income.
    assert sim.calculate("maintenance_loan_household_income", 2024)[4] == 0
    assert loan(sim, 4) == 8610
