"""Packaging extended producer responsibility disposal fee (pEPR).

``firm_packaging_epr_fee`` is a fee in law that the ONS classes as a tax on
products. It is kept out of ``firm_tax``, ``firm_only_tax`` and
``firm_borne_tax`` by design. These tests check that the fee parameters are
live under a reform, that the fee table has the shape the ruling fixes (2025
unmodulated, nothing before 2025, 2026 carried forward), and that supplying
the packaging inputs leaves the firm tax totals unchanged.
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.utils.packaging_epr import MATERIALS

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
FEE = "firm_packaging_epr_fee"
FEES = "gov.defra.packaging_epr.disposal_fee"
RATINGS = ("green", "amber", "red")
TAX_TOTALS = ("firm_tax", "firm_only_tax", "firm_borne_tax")

# A large producer: turnover over 2,000,000 and 100 tonnes of plastic.
PRODUCER = {
    "firm_turnover": {YEAR: 3_000_000},
    "firm_paybill": {YEAR: 400_000},
    "firm_employees": {YEAR: 10},
    "firm_taxable_trading_profit": {YEAR: 500_000},
}
PACKAGING = {
    "firm_packaging_household_tonnes_plastic": {YEAR: 100},
    "firm_packaging_household_tonnes_glass": {YEAR: 50},
    "firm_packaging_red_share": {YEAR: 0.5},
}


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def firm_simulation(inputs, reform=None):
    return Simulation(situation={"firms": {"firm": inputs}}, reform=reform)


def leaf(fees, rating, material):
    return getattr(getattr(fees, rating), material)


@pytest.fixture(scope="module")
def fee_parameters():
    return CountryTaxBenefitSystem().parameters.gov.defra.packaging_epr.disposal_fee


@pytest.mark.parametrize("material", MATERIALS)
def test_2025_fees_are_unmodulated_and_earlier_years_are_zero(fee_parameters, material):
    """2025 has no modulation (reg 64(1)): every rating holds the base fee.
    Before the 2025 assessment year every fee is 0."""
    in_2025 = {leaf(fee_parameters, r, material)("2025-01-01") for r in RATINGS}
    assert len(in_2025) == 1 and in_2025.pop() > 0
    for rating in RATINGS:
        assert leaf(fee_parameters, rating, material)("2024-01-01") == 0


@pytest.mark.parametrize("material", MATERIALS)
def test_2026_fees_are_ordered_and_carried_forward(fee_parameters, material):
    """In 2026 green <= amber < red, and later years read the 2026 fees."""
    green, amber, red = (
        leaf(fee_parameters, r, material)("2026-01-01") for r in RATINGS
    )
    assert green <= amber < red
    for rating in RATINGS:
        fee = leaf(fee_parameters, rating, material)
        assert fee("2027-01-01") == fee("2030-01-01") == fee("2026-01-01")


def test_a_fee_reform_changes_the_fee():
    """Amber plastic at 600 rather than 505: 100 x 600 = 60,000. The
    packaging is rated amber; unrated packaging would be red."""
    reform = {f"{FEES}.amber.plastic": {ALWAYS: 600}}
    inputs = {
        **PRODUCER,
        "firm_packaging_household_tonnes_plastic": {YEAR: 100},
        "firm_packaging_amber_share": {YEAR: 1},
    }
    baseline = firm_simulation(inputs)
    reformed = firm_simulation(inputs, reform=reform)
    assert values(baseline, FEE) == pytest.approx([50_500], abs=0.01)
    assert values(reformed, FEE) == pytest.approx([60_000], abs=0.01)


def test_a_threshold_reform_makes_a_firm_large():
    """Turnover 1,500,000 is under the 2,000,000 threshold; a reform to
    1,000,000 makes the firm large. No shares are supplied, so the
    packaging is red: 100 x 606 = 60,600."""
    reform = {
        "gov.defra.packaging_epr.large_producer.turnover_threshold": {ALWAYS: 1_000_000}
    }
    inputs = {
        "firm_turnover": {YEAR: 1_500_000},
        "firm_packaging_household_tonnes_plastic": {YEAR: 100},
    }
    assert values(firm_simulation(inputs), FEE).tolist() == [0]
    assert values(firm_simulation(inputs, reform=reform), FEE) == pytest.approx(
        [60_600], abs=0.01
    )


def test_a_charity_given_in_a_situation_pays_nothing():
    inputs = {**PRODUCER, **PACKAGING, "firm_is_charity": {YEAR: True}}
    simulation = firm_simulation(inputs)
    assert values(simulation, "firm_is_large_packaging_producer").tolist() == [1]
    assert values(simulation, FEE).tolist() == [0]


@pytest.mark.parametrize("variable", TAX_TOTALS)
def test_the_fee_is_not_in_the_firm_tax_totals(variable):
    """Supplying the packaging inputs gives a fee but leaves each firm tax
    total unchanged, and the fee is not a term of any of them."""
    without = firm_simulation(PRODUCER)
    with_packaging = firm_simulation({**PRODUCER, **PACKAGING})
    # 100 x (0.5 x 606 + 0.5 x 505) + 50 x (0.5 x 249 + 0.5 x 207)
    # = 55,550 + 11,400 = 66,950.
    assert values(with_packaging, FEE) == pytest.approx([66_950], abs=0.01)
    assert np.array_equal(values(with_packaging, variable), values(without, variable))
    adds = CountryTaxBenefitSystem().variables[variable].adds or []
    assert FEE not in adds
