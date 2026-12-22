"""Gate for the carbon border adjustment mechanism, paid by the importer.

firm_carbon_border_adjustment_mechanism charges embodied tonnes times the
sector rate, less relief, on every day from 1 January 2027. Only the January
to March 2027 rates are published; they are carried forward to later days,
not as a forecast. So 2026-27 charges 95 of 365 days and 2027-28 the whole
year. The seven inputs default to 0, so with them unset the charge is 0 in
every year, even under a reform. A reform to one quarter's rate moves only
the days of that quarter.

The totals are tested in test_firm_small_levies_totals.py.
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

# 1. Raise the cement rate to £20 for April to June 2027 only.
# 2. Raise the threshold to £150,000 for 2027-28 only.
REFORM = {
    f"{NODE}.rate.cement": {"2027-04-01.2027-06-30": 20},
    f"{NODE}.registration_threshold": {"2027-04-06.2028-04-05": 150_000},
}
ALL_RATES_REFORM = {
    **{f"{NODE}.rate.{sector}": {"2016-01-01.2030-12-31": 100} for sector in SECTORS},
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


def test_baseline_carries_the_first_quarter_rate_forward(reformed):
    """2,750 x 9.36 = 25,740 a year: 95 of 365 days in 2026-27 (1 January to
    5 April 2027) and the whole of 2027-28, at the carried-forward rate."""
    baseline = reformed.baseline
    full_year = CEMENT_TONNES * CEMENT_RATE
    assert values(baseline, 2026) == pytest.approx([full_year * 95 / 365] * 2)
    assert values(baseline, 2027) == pytest.approx([full_year] * 2)


def test_a_quarter_rate_reform_moves_only_its_days_in_2026_27(reformed):
    """90 days at 9.36 and 1 to 5 April 2027 at 20:
    2,750 x (9.36 x 90 + 20 x 5) / 365 = 2,750 x 942.4 / 365 = 7,100.27."""
    expected = CEMENT_TONNES * (CEMENT_RATE * 90 + 20 * 5) / 365
    assert values(reformed, 2026) == pytest.approx([expected] * 2)


def test_a_quarter_rate_reform_moves_2027_28(reformed):
    """2027-28 has 366 days; 6 April to 30 June 2027 is 86 of them at 20, the
    rest at 9.36: 2,750 x 9.36 + 2,750 x (20 - 9.36) x 86 / 366 = 25,740 +
    6,875.30 = 32,615.30. The £150,000 threshold leaves out the £100,000
    importer."""
    expected = CEMENT_TONNES * CEMENT_RATE + CEMENT_TONNES * (20 - CEMENT_RATE) * (
        86 / 366
    )
    assert values(reformed, 2027) == pytest.approx([0, expected])
    assert expected == pytest.approx(32_615.30, abs=0.01)
