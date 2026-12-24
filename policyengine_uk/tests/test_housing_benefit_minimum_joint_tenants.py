"""The 50p Housing Benefit minimum where tenants share a whole-penny rent.

Each family owes the rent divided by the number of people liable, which can be
a fraction of a penny. An award of exactly 49.5p a week, £25.74 a year, rounds
up to 50p and is payable (HB Regs 2006 regs 75 and 80(8)). One a sixtieth of a
penny a year lower is not."""

from fractions import Fraction
from math import ceil

import numpy as np

from policyengine_uk import Simulation

YEAR = 2025
LINE = Fraction(2_574)
# A single person aged 25 or over: £92.05 a week.
APPLICABLE_AMOUNT = 9_205 * 52
TAPER = Fraction(13, 20)
HOUSEHOLDS = 400


def test_shared_rent_is_payable_from_exactly_the_line():
    rng = np.random.default_rng(2980)
    people, benunits, households = {}, {}, {}
    expected = []
    for h in range(HOUSEHOLDS):
        tenants = int(rng.integers(1, 5))
        # Below the personal allowance, so nobody pays tax.
        pension = int(rng.integers(APPLICABLE_AMOUNT, 1_257_000))
        taper = TAPER * (pension - APPLICABLE_AMOUNT)
        # The first whole-penny rent that pays, or a penny less.
        rent = ceil((LINE + taper) * tenants) - int(rng.integers(0, 2))
        award = Fraction(rent, tenants) - taper
        members = [f"p{h}_{t}" for t in range(tenants)]
        for t, member in enumerate(members):
            people[member] = {
                "age": {YEAR: 40},
                "is_household_head": {YEAR: t == 0},
                "private_pension_income": {YEAR: pension / 100},
                "housing_benefit_reported": {YEAR: 1},
            }
            benunits[member] = {
                "members": [member],
                "claims_universal_credit": {YEAR: False},
                "liable_for_share_of_household_rent": {YEAR: t > 0},
            }
            expected.append(award if award >= LINE else Fraction(0))
        households[f"h{h}"] = {
            "members": members,
            "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
            "rent": {YEAR: rent / 100},
        }
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    assert (
        sim.calculate("housing_benefit_applicable_amount", YEAR)
        == np.float32(APPLICABLE_AMOUNT / 100)
    ).all()
    awards = np.asarray(sim.calculate("housing_benefit_entitlement", YEAR))
    expected = np.array([float(award) / 100 for award in expected])
    np.testing.assert_array_equal(awards > 0, expected > 0)
    np.testing.assert_allclose(awards, expected, atol=1e-5)
