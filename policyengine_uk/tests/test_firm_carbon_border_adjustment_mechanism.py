"""Gate for the carbon border adjustment mechanism, paid by the importer.

firm_carbon_border_adjustment_mechanism charges embodied tonnes times the
sector rate, less relief, only on days whose rates HM Treasury has published
(rate_published). Only 1 January to 31 March 2027 is published, so 2026-27
charges 90 of 365 days and 2027-28 gives 0. The seven inputs default to 0,
so with them unset the charge is 0 in every year, even under a reform. A
reform that marks 2027-28 published charges the stored rates for the whole
year.

These tests do not read firm_tax or firm_only_tax: the coordinator adds the
variable to them.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.variables.gov.hmrc.carbon_border_adjustment_mechanism.firm_carbon_border_adjustment_mechanism import (
    SECTORS,
)

VARIABLE = "firm_carbon_border_adjustment_mechanism"
NODE = "gov.hmrc.carbon_border_adjustment_mechanism"
INPUTS = (
    *(f"firm_cbam_emissions_{sector}" for sector in SECTORS),
    "firm_cbam_carbon_price_relief",
    "firm_cbam_goods_import_value",
)
YEARS = range(2016, 2029)
CEMENT_TONNES = 2_750
CEMENT_RATE = 9.36

# Firms that pay other firm taxes but import no CBAM goods.
FIRMS_WITHOUT_INPUTS = {
    "company": {
        "firm_taxable_trading_profit": {year: 1_000_000 for year in YEARS},
        "firm_paybill": {year: 400_000 for year in YEARS},
        "firm_uk_ets_emissions": {year: 10_000 for year in YEARS},
    },
    "sole_trader": {
        "firm_legal_form": {year: "SOLE_TRADER" for year in YEARS},
        "firm_taxable_trading_profit": {year: 60_000 for year in YEARS},
    },
}


def cement_importer(import_value):
    return {
        "firm_cbam_emissions_cement": {year: CEMENT_TONNES for year in (2026, 2027)},
        "firm_cbam_goods_import_value": {year: import_value for year in (2026, 2027)},
    }


# Two cement importers, one with imports of £100,000 and one of £200,000.
IMPORTERS = {
    "importer": cement_importer(100_000),
    "large_importer": cement_importer(200_000),
}

# 1. Mark every day of 2027-28 published.
# 2. Raise the cement rate to £20 for January to March 2027 only.
# 3. Raise the threshold to £150,000 for 2027-28 only.
REFORM = {
    f"{NODE}.rate_published": {"2027-04-06.2028-04-05": True},
    f"{NODE}.rate.cement": {"2027-01-01.2027-03-31": 20},
    f"{NODE}.registration_threshold": {"2027-04-06.2028-04-05": 150_000},
}
ALL_RATES_REFORM = {
    **{f"{NODE}.rate.{sector}": {"2016-01-01.2030-12-31": 100} for sector in SECTORS},
    f"{NODE}.rate_published": {"2016-01-01.2030-12-31": True},
}


def values(simulation, year):
    return np.asarray(simulation.calculate(VARIABLE, year), dtype=float)


@pytest.fixture(scope="module")
def unset():
    return Simulation(
        situation={"firms": FIRMS_WITHOUT_INPUTS}, reform=ALL_RATES_REFORM
    )


@pytest.fixture(scope="module")
def reformed():
    return Simulation(situation={"firms": IMPORTERS}, reform=REFORM)


def test_every_input_is_a_hidden_firm_input(unset):
    variables = unset.tax_benefit_system.variables
    for name in INPUTS:
        variable = variables[name]
        assert variable.entity.key == "firm", name
        assert variable.hidden_input, name
        assert not variable.formulas and not variable.adds, name
        assert variable.default_value == 0, name


def test_one_rate_per_sector(unset):
    parameters = unset.tax_benefit_system.parameters
    rates = parameters.get_child(f"{NODE}.rate")
    assert set(rates.children) == set(SECTORS)


@pytest.mark.parametrize("year", YEARS)
def test_zero_with_inputs_unset_even_under_a_rate_reform(unset, year):
    assert values(unset, year).tolist() == [0, 0]
    assert values(unset.baseline, year).tolist() == [0, 0]


def test_baseline_charges_only_the_published_quarter(reformed):
    """2,750 x 9.36 = 25,740 a year; 90 of 365 days in 2026-27, none in
    2027-28."""
    baseline = reformed.baseline
    expected = CEMENT_TONNES * CEMENT_RATE * 90 / 365
    assert values(baseline, 2026) == pytest.approx([expected] * 2)
    assert values(baseline, 2027).tolist() == [0, 0]


def test_a_quarter_rate_reform_moves_only_that_quarter(reformed):
    """2,750 x 20 x 90 / 365 = 13,561.64 in 2026-27."""
    expected = CEMENT_TONNES * 20 * 90 / 365
    assert values(reformed, 2026) == pytest.approx([expected] * 2)


def test_marking_2027_28_published_charges_the_stored_rate(reformed):
    """Every day of 2027-28 at the stored £9.36 (the £20 reform ended on 31
    March 2027): 2,750 x 9.36 = 25,740. The £150,000 threshold leaves out
    the £100,000 importer."""
    assert values(reformed, 2027) == pytest.approx([0, CEMENT_TONNES * CEMENT_RATE])
