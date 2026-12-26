"""Income assumed from capital when a reform sets the step to nil.

Each means test assumes an income for each step of capital, or part of one,
above a threshold: £4.35 a month for each £250 over £6,000 in Universal Credit
(SI 2013/376 reg. 72), and £1 a week for each £500 over £10,000 in Pension
Credit (SI 2002/1792 reg. 15(6)). Capital up to the threshold gives none,
whatever the step. Above it, ever smaller steps give an ever larger income, so
a step of nil leaves no award.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.tariff_income import tariff_steps

YEAR = 2026
LOCAL = "gov.local_authorities"
STEPS = [
    "gov.dwp.universal_credit.means_test.capital.tariff_income.step",
    "gov.dwp.pension_credit.income.capital.tariff_income.step",
    "gov.dwp.ESA.income.capital.tariff_income.step",
    "gov.dwp.JSA.income.capital.tariff_income.step",
    "gov.dwp.income_support.means_test.capital.tariff_income.step",
    "gov.dwp.housing_benefit.means_test.capital.working_age.tariff_income.step",
    "gov.dwp.housing_benefit.means_test.capital.pension_age.tariff_income.step",
    f"{LOCAL}.england.council_tax_reduction.pensioners.means_test.tariff_income.step",
    *(
        f"{LOCAL}.{nation}.council_tax_reduction.means_test.tariff_income.{age}.step"
        for nation in ("scotland", "wales")
        for age in ("pensioner", "working_age")
    ),
    *(
        f"{LOCAL}.{council}.council_tax_reduction.means_test.tariff_income_step"
        for council in (
            "kingston_upon_thames",
            "merton",
            "newham",
            "oxford",
            "westminster",
        )
    ),
]


def simulate(cases, step=None):
    """One adult in each household. A case is an age, inputs for the benefit
    unit and inputs for the household."""
    names = [f"home {i}" for i in range(len(cases))]
    timed = lambda inputs: {k: {YEAR: v} for k, v in inputs.items()}  # noqa: E731
    situation = {
        "people": {n: {"age": {YEAR: age}} for n, (age, _, _) in zip(names, cases)},
        "benunits": {
            n: {"members": [n]} | timed(inputs)
            for n, (_, inputs, _) in zip(names, cases)
        },
        "households": {
            n: {"members": [n]} | timed(inputs)
            for n, (_, _, inputs) in zip(names, cases)
        },
    }
    reform = None
    if step is not None:
        reform = {path: {"2015-01-01.2030-12-31": step} for path in STEPS}
    return Simulation(situation=situation, reform=reform)


@pytest.mark.parametrize("step", [0, -250])
@pytest.mark.parametrize(
    "award, tariff, capital, age, threshold, amount",
    [
        # £424.90 a month.
        (
            "universal_credit",
            "uc_tariff_income",
            "uc_assessable_capital",
            35,
            6_000,
            5_098.80,
        ),
        # £238 a week.
        (
            "pension_credit",
            "pension_credit_deemed_income",
            "pension_credit_assessable_capital",
            70,
            10_000,
            12_376,
        ),
    ],
)
def test_universal_credit_and_pension_credit(
    award, tariff, capital, age, threshold, amount, step
):
    capitals = [0, threshold, threshold + 0.01, threshold + 250]
    claims = {"would_claim_uc": True, "would_claim_pc": True}
    simulation = simulate([(age, claims | {capital: c}, {}) for c in capitals], step)
    np.testing.assert_allclose(
        simulation.calculate(award, YEAR), [amount, amount, 0, 0], atol=0.01
    )
    income = simulation.calculate(tariff, YEAR)
    assert income[:2].tolist() == [0, 0]
    assert np.isfinite(income).all() and (income[2:] > amount).all()


@pytest.mark.parametrize("step", [0, -250])
@pytest.mark.parametrize(
    "tariff, capital, threshold, inputs",
    [
        (f"{b}_tariff_income", f"{b}_assessable_capital", 6_000, {})
        for b in ("esa_income", "jsa_income", "income_support")
    ]
    + [
        (
            "housing_benefit_tariff_income",
            "housing_benefit_assessable_capital",
            threshold,
            {
                "housing_benefit_pension_age_regulations_apply": pension_age,
                "in_receipt_of_guarantee_credit": False,
                "in_receipt_of_savings_credit_only": False,
            },
        )
        for threshold, pension_age in ((6_000, False), (10_000, True))
    ],
)
def test_the_older_benefits(tariff, capital, threshold, inputs, step):
    capitals = [0, threshold, threshold + 0.01]
    simulation = simulate([(40, inputs | {capital: c}, {}) for c in capitals], step)
    income = simulation.calculate(tariff, YEAR)
    assert income[:2].tolist() == [0, 0]
    assert np.isfinite(income[2]) and income[2] > 100_000


@pytest.mark.parametrize(
    "country, council, age, threshold",
    [
        ("ENGLAND", "MAIDSTONE", 72, 10_000),
        ("WALES", "CARDIFF", 72, 10_000),
        ("WALES", "CARDIFF", 35, 6_000),
        ("SCOTLAND", "GLASGOW_CITY", 72, 10_000),
        ("SCOTLAND", "GLASGOW_CITY", 35, 6_000),
        ("ENGLAND", "KINGSTON_UPON_THAMES", 35, 6_000),
        ("ENGLAND", "MERTON", 35, 6_000),
        ("ENGLAND", "NEWHAM", 35, 6_000),
        ("ENGLAND", "OXFORD", 35, 6_000),
        ("ENGLAND", "WESTMINSTER", 35, 6_000),
    ],
)
def test_council_tax_reduction(country, council, age, threshold):
    family = {
        "would_claim_uc": False,
        "would_claim_pc": False,
        "claims_all_entitled_benefits": True,
        "council_tax_reduction_relevant_income_based_benefit": False,
    }
    home = {"country": country, "local_authority": council, "council_tax": 2_000}
    cases = [
        (age, family, home | {"savings": savings})
        for savings in (0, threshold, threshold + 1)
    ]
    current = simulate(cases).calculate("council_tax_reduction", YEAR)
    reformed = simulate(cases, 0).calculate("council_tax_reduction", YEAR)
    # The first two have no assumed income at any step.
    assert (current[:2] > 0).all()
    assert reformed.tolist() == [*current[:2].tolist(), 0]


def test_a_step_in_pounds_divides_as_before():
    excess = np.array([0, 0.01, 250, 250.01, 10_000], dtype=np.float32)
    steps = tariff_steps(excess, 250)
    assert steps.dtype == excess.dtype
    assert steps.tolist() == [0, 1, 1, 2, 40]
