"""The money purchase annual allowance (FA 2004 ss. 227ZA and 227B).

Someone who has flexibly accessed a pension pays the annual allowance charge
on money purchase input over £10,000 (£4,000 from 2017-18 to 2022-23), with
the rest of the annual allowance left for defined-benefit input. The amounts
in the examples are worked out by hand; the drawn cases are checked against
the two sections written out for one person at a time.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

CHARGEABLE = "pension_annual_allowance_chargeable_amount"
CHARGE = "personal_pension_contributions_tax"
LIMIT = "gov.hmrc.income_tax.allowances.annual_allowance.money_purchase"


def simulate(year, people, region="LONDON", benunits=None, reform=None):
    names = [f"person_{i}" for i in range(len(people))]
    return Simulation(
        situation={
            "people": {
                name: {
                    "age": {year: 60},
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


def saver(accessed=True, wages=60_000, employer=30_000, **others):
    return {
        "employment_income": wages,
        "employer_pension_contributions": employer,
        "has_flexibly_accessed_pension": accessed,
        **others,
    }


@pytest.mark.parametrize(
    "region, charge",
    [
        # £20,000 over the limit, on top of £47,430 of taxable income: 40%.
        ("LONDON", 8_000),
        ("WALES", 8_000),
        ("NORTHERN_IRELAND", 8_000),
        # 42% on £15,000 up to £62,430 and 45% on £5,000.
        ("SCOTLAND", 8_550),
    ],
)
def test_a_saver_drawing_flexibly_is_charged_over_ten_thousand(region, charge):
    # The partner and the second family have not drawn flexibly: no charge.
    people = [saver(), saver(accessed=False), saver(accessed=False)]
    simulation = simulate(
        2025, people, region, benunits=[["person_0", "person_1"], ["person_2"]]
    )
    np.testing.assert_allclose(
        simulation.calculate(CHARGEABLE, 2025), [20_000, 0, 0], atol=0.01
    )
    np.testing.assert_allclose(
        simulation.calculate(CHARGE, 2025), [charge, 0, 0], atol=0.01
    )


@pytest.mark.parametrize(
    "year, limit", [(2016, 10_000), (2017, 4_000), (2022, 4_000), (2023, 10_000)]
)
def test_the_limit_by_year_and_at_the_boundary(year, limit):
    people = [
        saver(employer=value) for value in (0, limit, limit + 1, limit + 5_000, -500)
    ]
    chargeable = simulate(year, people).calculate(CHARGEABLE, year)
    np.testing.assert_allclose(chargeable, [0, 0, 1, 5_000, 0], atol=0.01)


def test_defined_benefit_input_keeps_the_rest_of_the_allowance():
    # £60,000 allowance in 2025-26, with nothing brought forward.
    fixed = {
        "defined_benefit_pension_share": 0,
        "unused_pension_annual_allowance": 0,
    }
    people = [
        # £2,000 over the money purchase limit; £45,000 is within £50,000.
        saver(employer=12_000, defined_benefit_pension_input_amount=45_000, **fixed),
        # £2,000 and £55,000 - £50,000: £7,000, the same as £67,000 - £60,000.
        saver(employer=12_000, defined_benefit_pension_input_amount=55_000, **fixed),
        # Within the money purchase limit: only the default amount,
        # £63,000 - £60,000.
        saver(employer=8_000, defined_benefit_pension_input_amount=55_000, **fixed),
        # Unused allowance does not cover money purchase input.
        saver(
            employer=30_000,
            defined_benefit_pension_input_amount=0,
            defined_benefit_pension_share=0,
            unused_pension_annual_allowance=100_000,
        ),
    ]
    chargeable = simulate(2025, people).calculate(CHARGEABLE, 2025)
    np.testing.assert_allclose(chargeable, [2_000, 7_000, 3_000, 20_000], atol=0.01)


def test_a_reform_can_change_the_limit():
    reform = {LIMIT: {"2025": 25_000}}
    chargeable = simulate(2025, [saver()], reform=reform).calculate(CHARGEABLE, 2025)
    np.testing.assert_allclose(chargeable, [5_000], atol=0.01)


@pytest.mark.parametrize("year", [2016, 2019, 2024, 2029])
def test_drawn_savers_match_the_sections_written_out(year):
    rng = np.random.default_rng(year)
    amounts = [0, 3_999, 4_000, 4_001, 9_999, 10_000, 10_001, 40_000, 60_000, 95_000]
    people = [
        saver(
            accessed=bool(rng.integers(2)),
            wages=int(rng.integers(0, 400_000)),
            employer=int(rng.choice(amounts)),
            employee_pension_contributions=int(rng.choice(amounts)),
            defined_benefit_pension_share=0,
            defined_benefit_pension_input_amount=int(rng.choice(amounts)),
            unused_pension_annual_allowance=int(rng.choice([0, 500, 30_000])),
        )
        for _ in range(150)
    ]
    simulation = simulate(year, people)
    chargeable = simulation.calculate(CHARGEABLE, year)
    allowance = simulation.calculate("pension_annual_allowance", year)
    limit = 4_000 if 2017 <= year <= 2022 else 10_000
    expected = []
    for i, person in enumerate(people):
        money_purchase = (
            person["employer_pension_contributions"]
            + person["employee_pension_contributions"]
        )
        defined_benefit = person["defined_benefit_pension_input_amount"]
        annual = allowance[i] + person["unused_pension_annual_allowance"]
        amount = max(0, money_purchase + defined_benefit - annual)
        if person["has_flexibly_accessed_pension"] and money_purchase > limit:
            alternative = (money_purchase - limit) + max(
                0, defined_benefit - (annual - limit)
            )
            amount = max(amount, alternative)
        expected.append(amount)
    np.testing.assert_allclose(chargeable, expected, atol=0.05)
