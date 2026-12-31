"""Parents' Learning Allowance and Adult Dependants' Grant fall with income.

Education (Student Support) Regulations 2011 reg. 47: the maximum less half of
the dependants' income above a threshold (£14,910 and £8,746), and nothing where
that income exceeds £18,957.98 or £15,835.98. Income of exactly the limit still
leaves a penny, which Parents' Learning Allowance raises to £50. The income is
the partner's, adult dependants' and children's, not the student's own.
"""

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation


def simulate(year, families, reform=None):
    """Separate households in one simulation. A family is its members' inputs,
    its benefit unit's and its household's."""
    people, benunits, households = {}, {}, {}

    def dated(inputs):
        return {key: {year: value} for key, value in inputs.items()}

    for number, (members, benunit, household) in enumerate(families):
        names = [f"person_{number}_{place}" for place in range(len(members))]
        for name, member in zip(names, members):
            people[name] = dated({"age": 40, **member})
        benunits[f"benunit_{number}"] = {"members": names, **dated(benunit)}
        households[f"household_{number}"] = {
            "members": names,
            **dated({"region": "LONDON", **household}),
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


def of_first_members(simulation, variable, year, families):
    values = np.asarray(simulation.calculate(variable, year))
    return values[np.cumsum([0] + [len(family[0]) for family in families[:-1]])]


def splits(pence, count=40):
    """An amount in pence split over three inputs, in ``count`` fixed ways."""
    for step in range(1, count + 1):
        first = pence * (step * 37 % 101) // 101
        second = (pence - first) * (step * 53 % 97) // 97
        yield first, second, pence - first - second


STUDENT = {
    "current_education": "TERTIARY",
    "maintenance_loan_in_higher_education": True,
    "is_parent": True,
}
INCOMES = ("employment_income", "private_pension_income", "savings_interest_income")
GRANTS = ("parents_learning_allowance", "adult_dependants_grant")


def family(partner=None, student=None, child=None, **household):
    adults = [{**STUDENT, **(student or {})}] + ([partner] if partner else [])
    return adults + [{"age": 3, **(child or {})}], {}, household


def awards(families, year=2026, reform=None):
    simulation = simulate(year, families, reform)
    return [of_first_members(simulation, grant, year, families) for grant in GRANTS]


@pytest.mark.parametrize("year", [2025, 2026])
def test_the_reduction_and_the_income_limits(year):
    # A partner's pay, then the two awards worked out by hand.
    cases = [
        (0, 2_024, 3_545),
        (8_746, 2_024, 3_545),
        # £3,545 - £4,000 / 2.
        (12_746, 2_024, 1_545),
        (14_910, 2_024, 463),
        # £3,545 - £7,089.98 / 2 = £0.01.
        (15_835.98, 2_024 - 462.99, 0.01),
        (15_835.99, 2_024 - 462.995, 0),
        # £2,024 - £2,090 / 2.
        (17_000, 979, 0),
        # £2,024 - £4,000 / 2 = £24, paid as £50.
        (18_910, 50, 0),
        (18_957.98, 50, 0),
        (18_957.99, 0, 0),
        (40_000, 0, 0),
    ]
    families = [family({"employment_income": pay}) for pay, _, _ in cases]
    learning, adult = awards(families, year)
    np.testing.assert_allclose(learning, [case[1] for case in cases], atol=0.002)
    np.testing.assert_allclose(adult, [case[2] for case in cases], atol=0.002)


@pytest.mark.parametrize(
    "grant, limit, at_limit", [(0, 1_895_798, 50), (1, 1_583_598, 0.01)]
)
def test_incomes_that_add_up_to_exactly_the_limit(grant, limit, at_limit):
    families, expected = [], []
    for pence, award in ((0, at_limit), (1, 0)):
        for parts in splits(limit + pence):
            amounts = [part / 100 for part in parts]
            families.append(family(dict(zip(INCOMES, amounts))))
            # The same amounts, one of them the child's.
            partner = dict(zip(INCOMES, amounts[:2]))
            child = {"savings_interest_income": amounts[2]}
            families.append(family(partner, child=child))
            expected += [award, award]
    award = awards(families)[grant]
    np.testing.assert_allclose(award, expected, atol=0.002)


def test_the_students_own_income_does_not_count():
    families = [
        # A lone parent with pay of £30,000.
        family(student={"employment_income": 30_000}),
        family({"employment_income": 17_000}, {"employment_income": 20_000}),
        # A partner's loss is no income, and leaves the child's alone:
        # £2,024 - (£16,910 - £14,910) / 2.
        family(
            {"self_employment_income": -5_000},
            child={"savings_interest_income": 16_910},
        ),
    ]
    learning, adult = awards(families)
    np.testing.assert_allclose(learning, [2_024, 979, 1_024], atol=0.002)
    np.testing.assert_allclose(adult, [0, 0, 0], atol=0.002)


def test_a_high_household_income_brings_a_contribution():
    # Sch. 4 paras 3(3) and 9: £1 for each complete £8.73 of household income
    # over £39,796, after £1,130 for the child, up to £6,210. Reg. 103: it comes
    # off Adult Dependants' Grant, then Parents' Learning Allowance but £50. The
    # student's own income here is interest.
    cases = [
        # A lone parent with £40,926 - £1,130 = £39,796, then one step more.
        (None, 40_926, 2_024, 0),
        (None, 40_934.72, 2_024, 0),
        (None, 40_934.73, 2_023, 0),
        # £48,870 - £39,796 = £9,074, or 1,039 steps.
        (None, 50_000, 985, 0),
        # £58,870 - £39,796 = £19,074, or 2,184 steps.
        (None, 60_000, 50, 0),
        (None, 200_000, 50, 0),
        # £51,616 - £39,796 = £11,820, or 1,353 steps, off £1,545.
        (12_746, 40_000, 2_024, 192),
        # £61,616 - £39,796 = £21,820, or 2,499 steps. They use up the first
        # grant, £1,545, and £954 comes off the second.
        (12_746, 50_000, 1_070, 0),
        # £45,870 - £39,796 = £6,074, or 695 steps, off £979.
        (17_000, 30_000, 284, 0),
    ]
    families = [
        family(
            None if partner is None else {"employment_income": partner},
            {"savings_interest_income": own},
        )
        for partner, own, _, _ in cases
    ]
    learning, adult = awards(families)
    np.testing.assert_allclose(learning, [case[2] for case in cases], atol=0.002)
    np.testing.assert_allclose(adult, [case[3] for case in cases], atol=0.002)


def test_where_the_contribution_starts():
    # No child, so nothing comes off the student's interest. The grant is for
    # another adult dependant.
    cases = [(39_795.99, 3_545), (39_796, 3_545), (39_796.01, 3_545)]
    # The first complete £8.73.
    cases += [(39_804.72, 3_545), (39_804.73, 3_544)]
    student = {
        "maintenance_loan_in_higher_education": True,
        "adult_dependants_grant_has_other_adult_dependant": True,
    }
    families = [
        ([{**student, "savings_interest_income": interest}], {}, {})
        for interest, _ in cases
    ]
    _, adult = awards(families)
    np.testing.assert_allclose(adult, [case[1] for case in cases], atol=0.002)


def test_who_counts_in_the_contribution():
    interest = {"savings_interest_income": 30_000}
    young = {"age": 22}
    families = [
        # Sch. 4 para 4(1)(a): the student's pay doesn't count.
        family(student={"employment_income": 50_000}),
        family({"employment_income": 12_746}, {"employment_income": 40_000}),
        # Two students. £17,000 - £1,130 leaves £2,024 - £960 / 2 = £1,544.
        # Household income is £30,000 + £15,870 - £1,130 = £44,740, or 566 steps
        # over £39,796. The partner's own pay is excluded on their assessment,
        # so para 10 does not divide the £566. £1,544 - £566 = £978.
        family(
            {"employment_income": 17_000, "maintenance_loan_in_higher_education": True},
            interest,
        ),
        # A partner's trading loss doesn't come off their income.
        family({"employment_income": 20_000, "trading_loss": 5_000}),
    ]
    members, _, household = family({"employment_income": 90_000}, young)
    families.append((members, {"is_married": False}, household))
    learning, adult = awards(families)
    np.testing.assert_allclose(learning, [2_024, 2_024, 978, 0, 2_024], atol=0.002)
    np.testing.assert_allclose(adult, [0, 1_545, 0, 0, 0], atol=0.002)


def test_another_adult_dependant_and_another_family():
    # An adult dependant's £3,796 and a child's £6,950 are £10,746:
    # £3,545 - £2,000 / 2.
    dependant = {
        "adult_dependants_grant_has_other_adult_dependant": True,
        "adult_dependants_grant_other_adult_income": 3_796,
    }
    families = [
        family(student=dependant, child={"savings_interest_income": 6_950}),
        family({"employment_income": 90_000}),
        family(),
    ]
    learning, adult = awards(families)
    np.testing.assert_allclose(learning, [2_024, 0, 2_024], atol=0.002)
    np.testing.assert_allclose(adult, [2_545, 0, 0], atol=0.002)


def test_an_unmarried_partner_counts_from_25():
    # Reg. 42(1)(h). £2,024 - (£17,000 - £14,910) / 2 = £979.
    partner = {"employment_income": 17_000}
    families = []
    for age, married in ((24, False), (24, True), (25, False)):
        members, _, household = family(partner, {"age": age})
        families.append((members, {"is_married": married}, household))
    learning, _ = awards(families)
    np.testing.assert_allclose(learning, [2_024, 979, 979], atol=0.002)


def test_a_student_in_their_parents_benefit_unit():
    # The couple are the parents. A student of 26 has no partner or adult
    # dependant, so no grant (reg. 44(2)). One of 19 with an adult dependant
    # depends on the parents: £60,000 is 2,314 steps over £39,796, and
    # £3,545 - £2,314 = £1,231.
    course = {"maintenance_loan_in_higher_education": True}
    dependant = {"adult_dependants_grant_has_other_adult_dependant": True}
    father, mother = {"age": 55, "employment_income": 60_000}, {"age": 53}
    families = [
        ([{"age": 26, **course}, father, mother], {}, {}),
        ([{"age": 19, **course, **dependant}, father, mother], {}, {}),
        # The student's pay doesn't count, and £5,000 of interest counts once:
        # 2,887 steps leave £658.
        (
            [
                {"age": 19, **course, **dependant, "employment_income": 5_000},
                father,
                mother,
            ],
            {},
            {},
        ),
        (
            [
                {"age": 19, **course, **dependant, "savings_interest_income": 5_000},
                father,
                mother,
            ],
            {},
            {},
        ),
    ]
    _, adult = awards(families)
    np.testing.assert_allclose(adult, [0, 1_231, 1_231, 658], atol=0.002)


PARENTS_CHILD = {
    "age": 19,
    "maintenance_loan_in_higher_education": True,
    "adult_dependants_grant_has_other_adult_dependant": True,
}
BROTHER = {
    "age": 17,
    "current_education": "UPPER_SECONDARY",
    "employment_income": 10_000,
}


def adults_grant(student, parents, separate):
    """Adult Dependants' Grant of a student in the parents' benefit unit, or in
    one of their own in the parents' home."""
    names = ["student"] + [f"parent_{i}" for i in range(len(parents))]
    people = {
        name: {key: {2026: value} for key, value in inputs.items()}
        for name, inputs in zip(names, [student, *parents])
    }
    units = [names[:1], names[1:]] if separate else [names]
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {f"unit_{i}": {"members": who} for i, who in enumerate(units)},
            "households": {"home": {"members": names, "region": {2026: "LONDON"}}},
        }
    )
    return simulation.calculate("adult_dependants_grant", 2026)[0]


@pytest.mark.parametrize("separate", [False, True])
@pytest.mark.parametrize(
    "parents, award",
    [
        # £60,000 is 2,314 steps over £39,796.
        ([{"age": 50, "employment_income": 60_000}, {"age": 49}], 1_231),
        ([{"age": 50, "employment_income": 60_000}], 1_231),
        # A loss brought forward doesn't come off, so the whole £6,210 is due.
        ([{"age": 50, "self_employment_income": 1e5, "loss_relief": 6e4}], 0),
        # Pension contributions do. £55,000 is 1,741 steps over.
        (
            [
                {
                    "age": 50,
                    "employment_income": 60_000,
                    "employee_pension_contributions": 5_000,
                }
            ],
            1_804,
        ),
        # A brother's pay doesn't count, and £1,130 comes off for him:
        # £58,870 is 2,184 steps over.
        ([{"age": 50, "employment_income": 60_000}, BROTHER], 1_361),
    ],
)
def test_the_parents_income_brings_a_contribution(separate, parents, award):
    assert adults_grant(PARENTS_CHILD, parents, separate) == pytest.approx(award)


def test_which_older_people_are_the_students_parents():
    older = {"age": 60, "employment_income": 60_000}
    # In the student's own benefit unit, whatever the gap in age.
    assert adults_grant(PARENTS_CHILD, [older], False) == pytest.approx(1_231)
    # A lodger in the student's own home is no parent.
    head = {**PARENTS_CHILD, "is_household_head": True}
    lodger = {**older, "age": 45}
    assert adults_grant(head, [lodger], True) == pytest.approx(3_545)


def test_a_couple_far_apart_in_age():
    # £3,545 - (£12,746 - £8,746) / 2 = £1,545.
    student = {"age": 30, "maintenance_loan_in_higher_education": True}
    partner = {"age": 51, "employment_income": 12_746}
    child = {"age": 18, "current_education": "UPPER_SECONDARY"}
    families = [
        (members, {"is_couple": True}, {})
        for members in (
            [student, partner],
            [{**student, "age": 38}, {**partner, "age": 59}, child],
            [{**student, "age": 51}, {**partner, "age": 30}],
            # The student's own pay doesn't count.
            [{**student, "employment_income": 3_000}, partner],
        )
    ]
    _, adult = awards(families)
    np.testing.assert_allclose(adult, [1_545] * 4, atol=0.002)


def test_an_unmarried_student_under_25_does_not_share_the_contribution():
    # The partner of 23 has no partner in law, so nothing is split (Sch. 4
    # paras 1 and 10): £2,024 - £466.
    student = {"age": 23, "maintenance_loan_in_higher_education": True}
    members, _, household = family(
        student, {"age": 26, "savings_interest_income": 45_000}
    )
    learning, _ = awards([(members, {"is_married": False}, household)])
    np.testing.assert_allclose(learning, [1_558], atol=0.002)


def test_child_maintenance_is_the_childs_income():
    # Reg. 42(4): £12,000 + £3,000 is £15,000, so £2,024 - £90 / 2 and
    # £3,545 - £6,254 / 2.
    families = [family({"employment_income": 12_000}, {"maintenance_income": 3_000})]
    learning, adult = awards(families)
    np.testing.assert_allclose(learning, [1_979], atol=0.002)
    np.testing.assert_allclose(adult, [418], atol=0.002)


def test_a_lone_parents_own_parent_is_no_partner():
    grandparent = {"age": 60, "private_pension_income": 17_000}
    members, _, household = family(grandparent, {"age": 30})
    learning, adult = awards([(members, {"is_couple": False}, household)])
    np.testing.assert_allclose(learning, [2_024], atol=0.002)
    np.testing.assert_allclose(adult, [0], atol=0.002)


def test_two_students_share_a_contribution_from_one_income():
    # £45,000 - £1,130 is 466 steps over £39,796. The partner's assessment
    # also deducts £1,130 for the student. Sch 4 para 10 requires equal
    # assessments, so the full £466 comes off. £2,024 - £466 = £1,558.
    student = {"maintenance_loan_in_higher_education": True}
    families = [family(student, {"savings_interest_income": 45_000})]
    learning, _ = awards(families)
    np.testing.assert_allclose(learning, [1_558], atol=0.002)


def test_what_comes_off_a_dependants_income():
    # Reg. 42(2) and (5). A partner's £17,000 less £2,090 of pension
    # contributions is £14,910. A child of 17 paid £15,000 pays 20% tax and 8%
    # National Insurance over £12,570, £680.40, which leaves £14,319.60:
    # £3,545 - £5,573.60 / 2 = £758.20.
    negative = {
        "adult_dependants_grant_has_other_adult_dependant": True,
        "adult_dependants_grant_other_adult_income": -5_000,
    }
    families = [
        family({"employment_income": 17_000, "employee_pension_contributions": 2_090}),
        family({"employment_income": 17_000, "personal_pension_contributions": 2_090}),
        family(
            {"employment_income": 0},
            child={
                "age": 17,
                "current_education": "UPPER_SECONDARY",
                "employment_income": 15_000,
            },
        ),
        family({"employment_income": 17_000}, negative),
    ]
    learning, adult = awards(families)
    np.testing.assert_allclose(learning, [2_024, 2_024, 2_024, 979], atol=0.01)
    np.testing.assert_allclose(adult, [463, 463, 758.20, 0], atol=0.01)


CHILD_IN_WORK = {
    "age": 17,
    "current_education": "UPPER_SECONDARY",
    "employment_income": 15_000,
}


def test_which_of_a_childs_income_counts():
    # Reg. 42(2). £15,000 of pay is £14,319.60 after tax and National Insurance.
    # Employment and Support Allowance and sick pay don't count, nor does the
    # tax they add. All other income does, taxed or not.
    young = {"age": 5}
    maintenance = {"maintenance_income": 15_000}
    families = []
    for more in ({}, {"esa_contrib_reported": 2_000}, {"statutory_sick_pay": 1_000}):
        members, _, household = family(child={**CHILD_IN_WORK, **more})
        families.append(([*members, young], {}, household))
    families += [
        family(student=maintenance, child={"age": 5, source: 900})
        for source in (
            "lump_sum_income",
            "self_employment_income",
            "tax_free_savings_income",
        )
    ]
    for less in ({"ni_class_3": 500}, {"trading_loss": 700}):
        child = {**CHILD_IN_WORK, "employment_income": 12_000, **less}
        families.append(family(child=child))
    income = of_first_members(
        simulate(2026, families), "student_support_dependants_income", 2026, families
    )
    np.testing.assert_allclose(
        income, [14_319.60] * 3 + [15_900] * 3 + [12_000] * 2, atol=0.01
    )
    learning, _ = awards(families)
    # £2,024 - (£15,900 - £14,910) / 2.
    np.testing.assert_allclose(
        learning, [2_024] * 3 + [1_529] * 3 + [2_024] * 2, atol=0.01
    )


def test_losses_brought_forward_do_not_come_off():
    # Total income at Step 1 of section 23 of the Income Tax Act 2007 is before
    # the relief in section 83. A partner's £15,000 is not £12,000:
    # £2,024 - £90 / 2 and £3,545 - £6,254 / 2. A student's £50,000 is not
    # £40,000: 1,039 steps, off £2,024.
    families = [
        family({"self_employment_income": 15_000, "loss_relief": 3_000}),
        family(student={"self_employment_income": 50_000, "loss_relief": 10_000}),
    ]
    learning, adult = awards(families)
    np.testing.assert_allclose(learning, [1_979, 985], atol=0.002)
    np.testing.assert_allclose(adult, [418, 0], atol=0.002)


def test_a_taxable_profit_entered_without_the_profit_counts():
    families = [family({"taxable_self_employment_income": 17_000})]
    learning, adult = awards(families)
    np.testing.assert_allclose(learning, [979], atol=0.002)
    np.testing.assert_allclose(adult, [0], atol=0.002)


def awards_by_hand(student, partner, children, married):
    """Regs. 42, 46, 47 and 103 and Sch. 4 for a student with children, from
    the amounts entered."""

    def residual(person):
        taken_off = ("employee_pension_contributions", "personal_pension_contributions")
        return max(
            0,
            person["employment_income"]
            + person["self_employment_income"]
            + person["savings_interest_income"]
            - sum(person[name] for name in taken_off),
        )

    def net(child):
        pay = child["employment_income"]
        counted = pay + child["savings_interest_income"] + child["lump_sum_income"]
        return counted - 0.28 * max(0, pay - 12_570)

    counts = partner is not None and (married or student["age"] >= 25)
    partner_income = residual(partner) if counts else 0
    income = partner_income + sum(map(net, children)) + student["maintenance_income"]
    # The loan already excludes the pay from which net pay contributions came.
    own = max(
        0,
        student["self_employment_income"]
        + student["savings_interest_income"]
        - student["personal_pension_contributions"],
    )
    over = own + partner_income - 1_130 * len(children) - 39_796
    left = min(6_210, max(0, round(over * 100)) // 873)

    adult = 0
    if partner is not None and student["age"] >= 25 and income <= 15_835.98:
        adult = 3_545 - max(0, income - 8_746) / 2
    learning = 0
    if income <= 18_957.98:
        learning = max(50, 2_024 - max(0, income - 14_910) / 2)
    left_after = max(0, left - adult)
    return max(min(50, learning), learning - left_after), max(0, adult - left)


def test_drawn_families_match_the_regulations():
    rng = np.random.default_rng(3318)

    def amount(highest, share):
        return round(rng.uniform(0, highest), 2) if rng.random() < share else 0

    def drawn_adult(highest_pay, highest_interest):
        pay = amount(highest_pay, 0.7)
        profit = 1_001 + amount(20_000, 1) if rng.random() < 0.3 else 0
        return {
            "employment_income": pay,
            "self_employment_income": profit,
            "savings_interest_income": amount(highest_interest, 0.6),
            "loss_relief": amount(profit, 0.5),
            "trading_loss": 0 if profit else amount(5_000, 0.2),
            "employee_pension_contributions": amount(pay / 4, 0.4),
            "personal_pension_contributions": amount(pay / 4, 0.3),
        }

    families, expected = [], []
    for _ in range(300):
        student = {**STUDENT, **drawn_adult(40_000, 70_000)}
        student["age"] = int(rng.choice([24, 25, 40]))
        student["maintenance_income"] = amount(6_000, 0.3)
        partner = drawn_adult(15_000, 5_000) if rng.random() < 0.7 else None
        married = partner is not None and bool(rng.random() < 0.5)
        children = [
            {
                **CHILD_IN_WORK,
                "employment_income": amount(16_000, 0.3),
                "savings_interest_income": amount(900, 0.3),
                "lump_sum_income": amount(2_000, 0.2),
                "esa_contrib_reported": amount(4_000, 0.3),
                "statutory_sick_pay": amount(2_000, 0.3),
                "ni_class_3": amount(900, 0.2),
            }
            for _ in range(rng.integers(1, 3))
        ]
        # Both adults are flagged as the children's parents.
        adults = [student] + ([{**partner, "is_parent": True}] if partner else [])
        families.append((adults + children, {"is_married": married}, {}))
        expected.append(awards_by_hand(student, partner, children, married))
    learning, adult = awards(families)
    np.testing.assert_allclose(learning, [e[0] for e in expected], atol=0.01)
    np.testing.assert_allclose(adult, [e[1] for e in expected], atol=0.01)
    # The draw reaches every part of the rules.
    assert 0 < np.mean(learning == 50) < np.mean(learning > 50) < 1
    assert np.mean(adult > 0) > 0.05


def test_the_grants_are_paid_in_england_only():
    regions = ("LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND")
    families = [family({"employment_income": 12_746}, region=r) for r in regions]
    learning, adult = awards(families)
    np.testing.assert_allclose(learning, [2_024, 0, 0, 0])
    np.testing.assert_allclose(adult, [1_545, 0, 0, 0])


def test_a_reform_of_the_limit_and_the_maximum():
    # With a £3,000 maximum and a £20,000 limit, £20,000 of income leaves
    # £3,000 - £5,090 / 2 = £455.
    path = "gov.dfe.parents_learning_allowance"
    dates = "2026-01-01.2027-12-31"
    reform = Reform.from_dict(
        {f"{path}.maximum": {dates: 3_000}, f"{path}.income_limit": {dates: 20_000}},
        country_id="uk",
    )
    families = [family({"employment_income": pay}) for pay in (20_000, 20_000.01)]
    learning, _ = awards(families, reform=reform)
    np.testing.assert_allclose(learning, [455, 0], atol=0.002)


@pytest.mark.parametrize(
    "sibling, care_leaver, assessed, contribution, grant",
    [
        (False, False, 60_000, 2_314, 1_231),
        (True, False, 58_870, 2_184, 1_361),
        (True, True, 0, 0, 3_545),
    ],
)
def test_contribution_uses_the_loan_assessment(
    sibling, care_leaver, assessed, contribution, grant
):
    # Sch 4 paras 2, 3 and 9. Only another dependent child attracts £1,130.
    from policyengine_uk.tests.test_maintenance_loan_own_pay import calculate

    parents = [{"age": 60, "employment_income": 60_000}, {"age": 62}]
    if sibling:
        parents.append({"age": 12})
    student = {**PARENTS_CHILD, "age": 21, "maintenance_loan_care_leaver": care_leaver}
    names = [
        "maintenance_loan_household_income",
        "student_support_contribution",
        "adult_dependants_grant",
    ]
    results = calculate(names, [parents, [student]], year=2026)
    assert [r[-1] for r in results] == pytest.approx(
        [assessed, contribution, grant], abs=0.01
    )


def test_complete_steps_of_entered_household_income():
    # The first step and the 6,210th, at £39,796 + 6,210 × £8.73.
    incomes = [
        39_804.72,
        39_804.73,
        39_804.74,
        94_009.29,
        94_009.30,
        94_009.31,
        100_000,
    ]
    families = [
        family(student={"maintenance_loan_household_income": amount})
        for amount in incomes
    ]
    results = of_first_members(
        simulate(2026, families), "student_support_contribution", 2026, families
    )
    assert results == pytest.approx([0, 1, 1, 6_209, 6_210, 6_210, 6_210], abs=0.01)


def test_care_leaver_uses_net_partner_income_at_each_threshold():
    # The £3,000 pension contribution is deductible for both grants.
    cases = [
        (8_745.99, 3_545, 2_024),
        (8_746, 3_545, 2_024),
        (8_746.01, 3_544.995, 2_024),
        (14_909.99, 463.005, 2_024),
        (14_910, 463, 2_024),
        (14_910.01, 462.995, 2_023.995),
        (18_857.97, 0, 50.015),
        (18_857.98, 0, 50.01),
        (18_857.99, 0, 50.005),
        (18_858, 0, 50),
        (18_858.01, 0, 50),
    ]
    families = [
        family(
            {
                "employment_income": income + 3_000,
                "employee_pension_contributions": 3_000,
            },
            {"maintenance_loan_care_leaver": True},
        )
        for income, _, _ in cases
    ]
    learning, adult = awards(families)
    assert adult == pytest.approx([a for _, a, _ in cases], abs=0.01)
    assert learning == pytest.approx([p for _, _, p in cases], abs=0.01)
