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
        family({"employment_income": 17_000}, {"employment_income": 30_000}),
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
