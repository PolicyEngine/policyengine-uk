"""Net pay contributions lower the limit on residential finance cost relief.

The reduction is limited to adjusted total income, which starts from net
income (ITTOIA 2005 s. 274AA(6)), and contributions under a net pay
arrangement come off employment income before that (FA 2004 s. 193(2)). The
amounts are worked out by hand.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

RELIEVED = "property_finance_costs_relieved"


def simulate(year, people, region="LONDON", benunits=None, reform=None):
    names = [f"person_{i}" for i in range(len(people))]
    return Simulation(
        situation={
            "people": {
                name: {
                    "age": {year: 40},
                    **{key: {year: value} for key, value in person.items()},
                }
                for name, person in zip(names, people)
            },
            "benunits": {
                f"benunit_{i}": {"members": members}
                for i, members in enumerate(benunits or [[name] for name in names])
            },
            "households": {"household": {"members": names, "region": {year: region}}},
        },
        reform=reform,
    )


def landlord(contributions=2_000, wages=12_570, costs=10_000, **others):
    return {
        "employment_income": wages,
        "employee_pension_contributions": contributions,
        "property_income": 10_000,
        "property_finance_costs": costs,
        "savings_interest_income": 3_000,
        # An election would lower one partner's allowance by £1,260.
        "would_claim_marriage_allowance": False,
        **others,
    }


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_net_pay_contributions_lower_the_limit(region):
    people = [
        # £20,570 of net income without savings, less £12,570: £8,000
        # relieved. £2,000 of tax less £1,600.
        landlord(),
        # A partner and a second family with other contributions.
        landlord(0),
        landlord(10_000),
        # Relief at source is no deduction from net income.
        landlord(0, personal_pension_contributions=2_000),
        # Nobody gets relief on a contribution from age 75.
        landlord(age=75),
        landlord(-2_000),
        # Income far above the limit: the costs decide.
        landlord(wages=40_000),
    ]
    simulation = simulate(
        2025,
        people,
        region,
        benunits=[["person_0", "person_1"]] + [[f"person_{i}"] for i in range(2, 7)],
    )
    np.testing.assert_allclose(
        simulation.calculate(RELIEVED, 2025),
        [8_000, 10_000, 0, 10_000, 10_000, 10_000, 10_000],
        atol=0.01,
    )
    assert simulation.calculate("income_tax", 2025)[0] == pytest.approx(400, abs=0.01)


@pytest.mark.parametrize(
    "year, allowance, expected",
    [
        # Three quarters of the costs still came off the rent in 2017-18,
        # which leaves £2,500 of profit, less the £2,000.
        (2017, 11_500, 500),
        (2020, 12_500, 8_000),
        (2026, 12_570, 8_000),
    ],
)
def test_the_limit_by_year(year, allowance, expected):
    # Wages equal the allowance, so the profit less the £2,000 is the limit.
    relieved = simulate(year, [landlord(wages=allowance)]).calculate(RELIEVED, year)
    np.testing.assert_allclose(relieved, [expected], atol=0.01)


def test_drawn_landlords_match_the_section_written_out():
    rng = np.random.default_rng(274)
    people = [
        landlord(
            int(rng.integers(0, 9_000)),
            wages=int(rng.integers(9_000, 40_000)),
            costs=int(rng.choice([0, 4_000, 10_000, 25_000])),
        )
        for _ in range(200)
    ]
    expected = [
        min(
            p["property_finance_costs"],
            10_000,
            max(
                0,
                p["employment_income"]
                - p["employee_pension_contributions"]
                + 10_000
                - 12_570,
            ),
        )
        for p in people
    ]
    relieved = simulate(2025, people).calculate(RELIEVED, 2025)
    np.testing.assert_allclose(relieved, expected, atol=0.02)


def test_a_higher_personal_allowance_lowers_the_limit_further():
    path = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
    simulation = simulate(2025, [landlord()], reform={path: {"2025": 14_000}})
    np.testing.assert_allclose(simulation.calculate(RELIEVED, 2025), [6_570], atol=0.01)
