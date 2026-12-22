"""Gate for stamp taxes on shares at 1.5%, paid by depositary receipt issuers
and clearance service operators.

firm_stamp_tax_on_shares_higher_rate is gov.hmrc.stamp_taxes_on_shares.
higher_rate (1.5%) times firm_higher_rate_share_transfers from 2024-25. The
input defaults to 0, so with it unset the tax is 0 and nothing may move, even
under a reform to the rate. A reform to the 1.5% rate does not move the 0.5%
charge on purchases, and a reform to the 0.5% rate does not move this one.

These tests hold whether or not the tax has been added to firm_tax and
firm_only_tax: they compare the totals only where no firm supplies a
transfer.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
TAX = "firm_stamp_tax_on_shares_higher_rate"
INPUT = "firm_higher_rate_share_transfers"
RATE = "gov.hmrc.stamp_taxes_on_shares.higher_rate"
MAIN_TAX = "firm_stamp_tax_on_shares"
MAIN_RATE = "gov.hmrc.stamp_taxes_on_shares.rate"
TOTALS = ("firm_tax", "firm_only_tax")

FIRMS_WITHOUT_INPUT = {
    "company": {
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 10},
        "firm_chargeable_share_purchases": {YEAR: 20_000_000},
    },
}

# The depositary bank receives £10m of existing shares for its receipts, and
# also buys £20m of shares at 0.5%; the other firm only buys shares.
FIRMS_WITH_INPUT = {
    "depositary": {
        INPUT: {year: 10_000_000 for year in (2023, YEAR)},
        "firm_chargeable_share_purchases": {YEAR: 20_000_000},
        "firm_weight": {YEAR: 4},
    },
    "buyer": {
        "firm_chargeable_share_purchases": {YEAR: 20_000_000},
        "firm_weight": {YEAR: 10},
    },
}


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


@pytest.fixture(scope="module")
def unset():
    return Simulation(
        situation={"firms": FIRMS_WITHOUT_INPUT}, reform={RATE: {ALWAYS: 0.05}}
    )


@pytest.fixture(scope="module")
def supplied():
    return Simulation(
        situation={"firms": FIRMS_WITH_INPUT}, reform={RATE: {ALWAYS: 0.02}}
    )


@pytest.fixture(scope="module")
def main_rate_reformed():
    return Simulation(
        situation={"firms": FIRMS_WITH_INPUT}, reform={MAIN_RATE: {ALWAYS: 0.01}}
    )


def test_a_rate_reform_changes_nothing_with_the_input_unset(unset):
    for simulation in (unset, unset.baseline):
        assert values(simulation, TAX).tolist() == [0]
    for variable in TOTALS:
        baseline = values(unset.baseline, variable)
        assert baseline.sum() > 0
        assert np.array_equal(values(unset, variable), baseline)


def test_the_tax_is_the_rate_times_transfers(supplied):
    # 1.5% x 10,000,000; under the reform 2% x 10,000,000.
    assert values(supplied.baseline, TAX) == pytest.approx([150_000, 0], abs=0.01)
    assert values(supplied, TAX) == pytest.approx([200_000, 0], abs=0.01)


def test_years_before_2024_are_not_modelled(supplied):
    assert values(supplied.baseline, TAX, 2023).tolist() == [0, 0]


def test_a_rate_reform_moves_the_weighted_change(supplied):
    """4 firms x 10m x (2% - 1.5%). firm_tax_change_total is 0 in any
    situation, so call its helper."""
    change = _weighted_change(_firms(supplied), _firms(supplied.baseline), TAX, YEAR)
    assert change == pytest.approx(4 * 10_000_000 * 0.005, abs=0.01)


def test_the_higher_rate_does_not_move_the_main_charge(supplied):
    assert values(supplied.baseline, MAIN_TAX) == pytest.approx(
        [100_000, 100_000], abs=0.01
    )
    assert np.array_equal(
        values(supplied, MAIN_TAX), values(supplied.baseline, MAIN_TAX)
    )


def test_the_main_rate_does_not_move_the_higher_charge(main_rate_reformed):
    assert values(main_rate_reformed, MAIN_TAX) == pytest.approx(
        [200_000, 200_000], abs=0.01
    )
    assert np.array_equal(
        values(main_rate_reformed, TAX), values(main_rate_reformed.baseline, TAX)
    )


def test_parameter_and_input(unset):
    system = unset.baseline.tax_benefit_system
    rate = system.parameters.get_child(RATE)
    for year in (2016, 2023, 2024, 2026, 2027, 2030):
        assert rate(f"{year}-01-01") == 0.015
    variable = system.variables[INPUT]
    assert variable.entity.key == "firm"
    assert variable.hidden_input
    assert variable.default_value == 0
    assert not variable.formulas
