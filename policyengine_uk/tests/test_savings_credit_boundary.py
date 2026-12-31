"""Annual Savings Credit before weekly rounding (SPCA 2002 s 3)."""

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
YEAR = 2025
COUNCILS = {
    "WALES": "CARDIFF",
    "ENGLAND": "MAIDSTONE",
    "SCOTLAND": "GLASGOW_CITY",
    "NORTHERN_IRELAND": "BELFAST",
}


def tenants():
    people, units, homes = {}, {}, {}
    # Regs 6 and 7, 15 April 2025. At equality the assessed income is
    # 52 * (guarantee + 3/2 * (guarantee - threshold)).
    # Single: 52 * (227.10 + 3/2 * 28.83) = 14,057.94
    # Couple: 52 * (346.60 + 3/2 * 32.26) = 20,539.48
    # Subtract profit less the £260/£520 disregard and the partner's pension.
    for country, council in COUNCILS.items():
        for pensions in ([699794], [373948, 1000000], [1000000, 373948]):
            for penny in (-1, 0, 1):
                key = str(len(units))
                names = []
                for pension in pensions:
                    trader = pension != 1000000
                    name = f"p{len(people)}"
                    names.append(name)
                    people[name] = {
                        "age": {YEAR: 80},
                        "is_claimant_or_partner": {YEAR: True},
                        "state_pension": {YEAR: (pension + penny * trader) / 100},
                        "self_employment_income": {YEAR: 7320 if trader else 0},
                    }
                units[key] = {
                    "members": names,
                    "would_claim_pc": {YEAR: True},
                    "would_claim_housing_benefit": {YEAR: True},
                }
                homes[key] = {
                    "members": names,
                    "country": {YEAR: country},
                    "local_authority": {YEAR: council},
                    "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
                    "rent": {YEAR: 7800},
                    "council_tax": {YEAR: 1500},
                    "savings": {YEAR: 0},
                }
    return Simulation(situation=dict(people=people, benunits=units, households=homes))


def test_savings_credit_ends_at_equality():
    # A is capped. B rises by 2/5 of a penny for each penny of income.
    expected = np.tile(np.array([0.0040, 0.0000, 0.0000], dtype=np.float32), 12)
    sim = tenants()
    np.testing.assert_array_equal(sim.calculate("savings_credit", YEAR), expected)
    np.testing.assert_array_equal(
        sim.calculate("in_receipt_of_savings_credit_only", YEAR), expected > 0
    )
    control = tenants()
    control.set_input("savings_credit", YEAR, expected)
    for benefit in ("housing_benefit", "council_tax_benefit"):
        np.testing.assert_array_equal(
            sim.calculate(benefit, YEAR), control.calculate(benefit, YEAR)
        )


def test_threshold_and_maximum():
    # At £198.27 * 52 the first extra penny earns 3/5 of a penny.
    # At £227.10 * 52 the maximum is £899.4960, then B rises at 2/5.
    pensions = [10310.03, 10310.04, 10310.05, 11809.19, 11809.20, 11809.21]
    sim = Simulation(
        situation={
            "people": {
                str(i): {"age": {YEAR: 80}, "state_pension": {YEAR: pension}}
                for i, pension in enumerate(pensions)
            },
            "benunits": {str(i): {"members": [str(i)]} for i in range(6)},
            "households": {str(i): {"members": [str(i)]} for i in range(6)},
        }
    )
    expected = [0.0000, 0.0000, 0.0060, 899.4900, 899.4960, 899.4920]
    np.testing.assert_array_equal(
        sim.calculate("savings_credit", YEAR), np.array(expected, dtype=np.float32)
    )


@pytest.mark.parametrize(
    "name, value",
    [
        ("pension_credit_income", 14057.945),
        ("savings_credit_income", 0),
        ("minimum_guarantee", 11000),
        ("standard_minimum_guarantee", 11000),
    ],
)
def test_supplied_amounts_override_assessment(name, value):
    sim = tenants()
    sim.set_input(name, YEAR, np.full(36, value))
    # For the first single tenant each override either exhausts A or
    # increases B beyond A, in place of the computed £0.0040.
    assert sim.calculate("savings_credit", YEAR)[0] == 0.0000


def test_fractional_penny_preserves_stored_income():
    sim = tenants()
    pensions = np.full(60, 6997.935)
    sim.set_input("state_pension", YEAR, pensions)
    # The fraction cannot be recovered as whole pence. Use the stored
    # operands, including the original float32 subtraction for B.
    guarantee = np.float32(11809.20)
    income = np.float32(np.float32(6997.935) + 7320 - 260)
    a = 0.6 * (float(guarantee) - 198.27 * 52)
    b = np.float32(0.4 * (income - guarantee))
    assert sim.calculate("savings_credit", YEAR)[0] == np.float32(a - b)
