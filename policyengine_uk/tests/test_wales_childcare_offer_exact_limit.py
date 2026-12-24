"""A parent in Wales whose income adds up to exactly £100,000 is within the limit.

The Childcare Offer for Wales takes parents with gross income of no more than
£100,000 a year each. Pay of £75,516.70, a pension of £19,529.60 and interest
of £4,953.70 are exactly that, but added as stored 32-bit numbers they come to
£100,000.0078.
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


CONDITION = "wales_childcare_offer_parent_condition"
INCOMES = ("employment_income", "private_pension_income", "savings_interest_income")
# Benefits count as income, so these parents get none.
NO_CHILD_BENEFIT = {"child_benefit": 0, "would_claim_uc": False}
WALES = {"region": "WALES"}
# £8.21 (2019) and £12.71 (2026) x 16 hours x 52 weeks: the least pay that
# meets the offer's other test.
LEAST_PAY = {2019: 6_830.72, 2026: 10_574.72}


def three_incomes(pence):
    for parts in splits(pence):
        yield dict(zip(INCOMES, (part / 100 for part in parts)))


@pytest.mark.parametrize("year", [2019, 2026])
def test_income_of_exactly_100_000_is_within_the_limit(year):
    known = dict(zip(INCOMES, (75_516.70, 19_529.60, 4_953.70)))
    families = [([known, {"age": 3}], NO_CHILD_BENEFIT, WALES)]
    expected = [True]
    for pence, within in ((9_999_999, True), (10_000_000, True), (10_000_001, False)):
        for incomes in three_incomes(pence):
            families.append(([incomes, {"age": 3}], NO_CHILD_BENEFIT, WALES))
            enough_pay = incomes["employment_income"] >= LEAST_PAY[year]
            expected.append(within and enough_pay)
    simulation = simulate(year, families)
    result = of_first_members(simulation, CONDITION, year, families)
    np.testing.assert_array_equal(result, expected)


def test_a_couple_shares_child_benefit_and_a_loss_counts():
    # Child Benefit of £1,406.60 (£27.05 x 52) is £703.30 for each of a couple,
    # so £99,296.70 of other income is exactly the limit. Pay of £110,000.55
    # with a loss of £10,000.55 is £100,000 for a parent without it. A couple
    # needs both parents within the limit.
    partner = {"employment_income": 20_000}
    families, expected = [], []
    for pence, within in ((-1, True), (0, True), (1, False)):
        for incomes in three_incomes(9_929_670 + pence):
            if incomes["employment_income"] < LEAST_PAY[2026]:
                continue
            families.append(
                (
                    [incomes, partner, {"age": 3}],
                    {"child_benefit": 1_406.60, "would_claim_uc": False},
                    WALES,
                )
            )
            expected.append(within)
        loss = {
            "employment_income": (11_000_055 + pence) / 100,
            "self_employment_income": -10_000.55,
        }
        families.append(([loss, {"age": 3}], NO_CHILD_BENEFIT, WALES))
        expected.append(within)
    # A second family with no income doesn't meet the earnings test.
    families.append(([{}, {"age": 3}], NO_CHILD_BENEFIT, WALES))
    expected.append(False)
    simulation = simulate(2026, families)
    result = of_first_members(simulation, CONDITION, 2026, families)
    np.testing.assert_array_equal(result, expected)


def test_statutory_pay_that_adds_up_to_the_limit():
    # Statutory pay is a sum of its own: £73.74 + £15,722.53 is stored as
    # £15,796.2705.
    names = ("employment_income", "statutory_sick_pay", "statutory_maternity_pay")
    known = (84_203.73, 73.74, 15_722.53)
    families = [([dict(zip(names, known)), {"age": 3}], NO_CHILD_BENEFIT, WALES)]
    expected = [True]
    for pence, within in ((-1, True), (0, True), (1, False)):
        for step in range(100):
            sick_pay = step * 7_919 % 500_000
            maternity_pay = step * 104_729 % 1_600_000
            pay = 10_000_000 + pence - sick_pay - maternity_pay
            amounts = (pay / 100, sick_pay / 100, maternity_pay / 100)
            incomes = dict(zip(names, amounts))
            families.append(([incomes, {"age": 3}], NO_CHILD_BENEFIT, WALES))
            expected.append(within)
    simulation = simulate(2026, families)
    result = of_first_members(simulation, CONDITION, 2026, families)
    np.testing.assert_array_equal(result, expected)


def test_a_reformed_limit_holds_at_the_exact_amount():
    reform = Reform.from_dict(
        {
            "gov.welsh_government.childcare_offer.income.limit": {
                "2026-01-01.2027-12-31": 80_000
            }
        },
        country_id="uk",
    )
    families, expected = [], []
    for pence, within in ((8_000_000, True), (8_000_001, False)):
        for incomes in three_incomes(pence):
            families.append(([incomes, {"age": 3}], NO_CHILD_BENEFIT, WALES))
            expected.append(within and incomes["employment_income"] >= 10_574.72)
    simulation = simulate(2026, families, reform)
    result = of_first_members(simulation, CONDITION, 2026, families)
    np.testing.assert_array_equal(result, expected)


def test_the_offer_is_paid_in_wales_only():
    known = dict(zip(INCOMES, (75_516.70, 19_529.60, 4_953.70)))
    regions = ("WALES", "LONDON", "SCOTLAND", "NORTHERN_IRELAND")
    families = [
        ([known, {"age": 3}], NO_CHILD_BENEFIT, {"region": region})
        for region in regions
    ]
    simulation = simulate(2026, families)
    offer = simulation.calculate("wales_childcare_offer", 2026)
    np.testing.assert_array_equal(np.asarray(offer) > 0, [True, False, False, False])
