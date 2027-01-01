"""Tax on earnings leaves out carer payments that nobody pays.

HB (SPC) regs 33(12) and 36 and SPC reg 17(10)(a) take off the tax on earnings. A
trader's notional tax in Housing Benefit and Income Support is a separate gap, so the
amounts of those two are checked for an employee.
"""

import numpy as np
import pytest
from policyengine_core import periods

from policyengine_uk import Simulation
from policyengine_uk.tests.test_carers_allowance_supplement import simulate
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    NO_EARNINGS,
    person_variable_with_inputs,
)

PAYMENTS = ("carers_allowance", "carer_support_payment")
TRADER = {
    "age": 70,
    "self_employment_income": 12_000,
    "private_pension_income": 9_000,
    "savings_interest_income": 6_000,
    "housing_benefit_reported": 1,
}
CLAIMS = {"would_claim_uc": False, "would_claim_pc": False}
HOME = {"tenure_type": "RENT_FROM_COUNCIL", "rent": 14_000, "num_bedrooms": 1}


@pytest.mark.parametrize("entered", [{}, dict.fromkeys(PAYMENTS, 0)])
@pytest.mark.parametrize("care", [0, 40])
def test_employee_housing_benefit(entered, care):
    person = {
        "age": 70,
        "care_hours": care,
        "employment_income": 12_000,
        "private_pension_income": 9_000,
        "housing_benefit_reported": 1,
    }
    sim = simulate(2026, [([{**person, **entered}], CLAIMS, HOME)], country="ENGLAND")
    assert sim.calculate("carers_allowance", 2026)[0] == 0
    # The pension is below £12,570, so all the tax comes from the pay:
    # 20% × (£21,000 - £12,570) = £1,686. Housing Benefit is
    # £14,000 - 65% × (£21,000 - £260 - £1,686 - £238 × 52).
    assert sim.calculate(NO_EARNINGS, 2026)[0] == 0
    assert sim.calculate("housing_benefit", 2026)[0] == pytest.approx(
        9659.3000, abs=0.001
    )


@pytest.mark.parametrize("entered", [{}, dict.fromkeys(PAYMENTS, 0)])
def test_scottish_trader_tax_without_profit(entered):
    sim = simulate(2025, [([{**TRADER, **entered}], CLAIMS, HOME)])
    for name in (*PAYMENTS, "carers_allowance_supplement", "scottish_carer_supplement"):
        assert sim.calculate(name, 2025)[0] == 0
    # £9,000 pension leaves £3,570 of allowance. The rest of the interest
    # fits in the starting rate. With profit, 19% of £2,827 plus 20% of
    # (£8,430 - £2,827 + £5,000) is £2,657.73.
    assert sim.calculate(NO_EARNINGS, 2025)[0] == 0
    assert sim.calculate("income_tax", 2025)[0] == pytest.approx(2657.7300, abs=0.001)


@pytest.mark.parametrize("year,limit", [(2024, 151), (2025, 196), (2026, 204)])
def test_payments_at_weekly_limit(year, limit):
    homes = []
    for country in ("ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"):
        for age in (45, 70):
            for source in ("employment_income", "self_employment_income"):
                for penny in (-1, 0, 1):
                    # CSP uses 52 weeks for both sources. For Carer's
                    # Allowance, round profit up to the first annual penny
                    # giving that weekly sum after multiplying by 7 / 365.
                    pence = limit * 100 + penny
                    csp = country == "SCOTLAND" and year >= 2025
                    annual = (
                        pence * 52
                        if source == "employment_income" or csp
                        else (pence * 365 + 6) // 7
                    )
                    homes.append(
                        ([{"age": age, source: annual / 100}], {}, {"country": country})
                    )
    sim = simulate(year, homes)
    actual = [sim.calculate(name, year) for name in PAYMENTS]
    np.testing.assert_array_equal(sum(actual) > 0, np.tile([True, True, False], 16))
    inputs = dict.fromkeys(
        ("employment_income", "self_employment_income"), np.zeros(len(homes))
    )
    for name, expected in zip(PAYMENTS, actual):
        result = person_variable_with_inputs(sim, periods.period(year), inputs, name)
        np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize("reverse", [False, True])
def test_couple_sharing_with_another_family(reverse):
    couple = ["carer", "partner"]
    if reverse:
        couple.reverse()
    members = [*couple, "other"]
    facts = {
        "carer": {"age": 45, "care_hours": 40, "employment_income": 12_000},
        "partner": {"age": 46},
        "other": {"age": 70, "care_hours": 40, "state_pension": 3_000},
        "neighbour": {"age": 45, "care_hours": 40},
    }
    sim = Simulation(
        situation={
            "people": {
                name: {key: {2025: value} for key, value in facts[name].items()}
                for name in [*members, "neighbour"]
            },
            "benunits": {
                "couple": {"members": couple},
                "second": {"members": ["other"]},
                "third": {"members": ["neighbour"]},
            },
            "households": {
                "shared": {"members": members, "country": {2025: "ENGLAND"}},
                "separate": {"members": ["neighbour"], "country": {2025: "SCOTLAND"}},
            },
        }
    )
    inputs = {"employment_income": np.zeros(4)}
    # £83.30 × 52 less the second family's £3,000 State Pension.
    for name, expected in zip(PAYMENTS, ([0, 0, 1331.6000, 0], [0, 0, 0, 4331.6000])):
        result = person_variable_with_inputs(sim, periods.period(2025), inputs, name)
        np.testing.assert_allclose(result, expected, atol=0.001, rtol=0)


def test_entered_payments_and_caller_override():
    sim = simulate(2025, [([{**TRADER, "carer_support_payment": 900}], CLAIMS, HOME)])
    inputs = {"self_employment_income": np.zeros(1)}
    period = periods.period(2025)
    for name, amount in zip(PAYMENTS, (0.0000, 900.0000)):
        assert person_variable_with_inputs(sim, period, inputs, name)[0] == amount
        override = {**inputs, name: np.array([250.0000])}
        result = person_variable_with_inputs(sim, period, override, name)
        assert result[0] == 250.0000


@pytest.fixture(scope="module")
def glasgow():
    home = {
        **HOME,
        "local_authority": "GLASGOW_CITY",
        "region": "SCOTLAND",
        "savings": 0,
        "council_tax": 2_500,
    }
    claims = {**CLAIMS, "would_claim_council_tax_reduction": True}
    return simulate(2025, [([TRADER], claims, home)])


def test_pension_credit_income(glasgow):
    # Profit below the allowance bears no notional tax. (£21,000 - £260) / 12.
    assert glasgow.calculate("pension_credit_income", 2025)[0] / 12 == pytest.approx(
        1728.3333, abs=0.001
    )


def test_glasgow_reduction(glasgow):
    # £2,500 - 20% × (£20,740 - £12,708.80).
    assert glasgow.calculate("council_tax_reduction", 2025)[0] == pytest.approx(
        893.7600, abs=0.001
    )


def test_personal_allowance_and_savings_starting_rate():
    # With £6,000 interest the £5,000 starting rate and £1,000 savings
    # allowance cover it all at £12,570. At £17,570 the starting rate is
    # exhausted. Each £1 below that point restores £1 of the band.
    homes = [
        ([{**TRADER, "private_pension_income": pension + penny}], CLAIMS, HOME)
        for pension in (12_570, 17_570)
        for penny in (-0.01, 0, 0.01)
    ]
    sim = simulate(2025, homes, country="ENGLAND")
    # Above the allowance, 20% on the pension excess and 20% on the
    # displaced savings, capped at £5,000 of displaced savings.
    np.testing.assert_allclose(
        sim.calculate(NO_EARNINGS, 2025),
        [0.0000, 0.0000, 0.0040, 1999.9960, 2000.0000, 2000.0020],
        atol=0.001,
        rtol=0,
    )
