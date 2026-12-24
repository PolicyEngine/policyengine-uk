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
        # £61,616 - £39,796 = £21,820, or 2,499 steps: £1,545, then £954.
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


def test_who_counts_in_the_contribution():
    interest = {"savings_interest_income": 30_000}
    young = {"age": 22}
    families = [
        # Sch. 4 para 4(1)(a): the student's pay doesn't count.
        family(student={"employment_income": 50_000}),
        family({"employment_income": 12_746}, {"employment_income": 40_000}),
        # Two students. £17,000 - £1,130 leaves £2,024 - £960 / 2 = £1,544.
        # Household income is £30,000 + £15,870 - £1,130 = £44,740, or 566 steps
        # over £39,796, shared between them (para 10): £1,544 - £283.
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
    np.testing.assert_allclose(learning, [2_024, 2_024, 1_261, 0, 2_024], atol=0.002)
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
    # £45,000 - £1,130 is 466 steps over £39,796: £2,024 - £233 = £1,791.
    student = {"maintenance_loan_in_higher_education": True}
    families = [family(student, {"savings_interest_income": 45_000})]
    learning, _ = awards(families)
    np.testing.assert_allclose(learning, [1_791], atol=0.002)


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
