"""Stamp duty and stamp duty reserve tax on the UK shares firms buy.

firm_stamp_tax_on_shares is gov.hmrc.stamp_taxes_on_shares.rate (0.5%) times
the supplied firm_chargeable_share_purchases, which defaults to 0. So with the
input unset the tax is 0 and nothing may move, even under a reform to the
rate.

These tests hold whether or not firm_stamp_tax_on_shares has been added to
firm_tax and firm_only_tax: they compare the totals only where no firm
supplies a purchase.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)

YEAR = 2027
ALWAYS = "2020-01-01.2035-12-31"
TAX = "firm_stamp_tax_on_shares"
INPUT = "firm_chargeable_share_purchases"
RATE = "gov.hmrc.stamp_taxes_on_shares.rate"
TOTALS = ("firm_tax", "firm_only_tax", "firm_borne_tax")
UNCHANGED = ("corporation_tax", "firm_stamp_duty_land_tax", "firm_borne_tax")

FIRMS_WITHOUT_INPUT = {
    "company": {
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 10},
    },
    "land_buyer": {"firm_non_residential_consideration": {YEAR: 1_000_000}},
}

# The acquirer pays 100,000 at 0.5%, the company buying back its shares
# 250,000, and the last firm buys none.
FIRMS_WITH_INPUT = {
    "acquirer": {
        INPUT: {YEAR: 20_000_000},
        "firm_weight": {YEAR: 5},
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
    },
    "buyback": {INPUT: {YEAR: 50_000_000}, "firm_weight": {YEAR: 2}},
    "other": {
        "firm_weight": {YEAR: 100},
        "firm_non_residential_consideration": {YEAR: 1_000_000},
    },
}


def values(simulation, variable):
    return np.asarray(simulation.calculate(variable, YEAR), dtype=float)


@pytest.fixture(scope="module")
def unset():
    return Simulation(
        situation={"firms": FIRMS_WITHOUT_INPUT}, reform={RATE: {ALWAYS: 0.05}}
    )


@pytest.fixture(scope="module", params=[0.01, 0], ids=["doubled", "abolished"])
def supplied(request):
    """The reformed rate and a simulation of it, with its baseline."""
    return request.param, Simulation(
        situation={"firms": FIRMS_WITH_INPUT},
        reform={RATE: {ALWAYS: request.param}},
    )


def test_a_rate_reform_changes_nothing_with_the_input_unset(unset):
    for simulation in (unset, unset.baseline):
        assert values(simulation, TAX).tolist() == [0, 0]
    assert values(unset.baseline, "firm_tax").sum() > 0
    for variable in TOTALS:
        assert np.array_equal(values(unset, variable), values(unset.baseline, variable))


def test_the_tax_is_the_rate_times_purchases(supplied):
    rate, simulation = supplied
    assert values(simulation.baseline, TAX) == pytest.approx(
        [100_000, 250_000, 0], abs=0.01
    )
    assert values(simulation, TAX) == pytest.approx(
        [20_000_000 * rate, 50_000_000 * rate, 0], abs=0.01
    )


def test_a_rate_reform_moves_the_weighted_change(supplied):
    """5 x 20m + 2 x 50m = 200m of purchases, times the change in the rate.
    firm_tax_change_total is 0 in any situation, so call its helper."""
    rate, simulation = supplied
    change = _weighted_change(
        _firms(simulation), _firms(simulation.baseline), TAX, YEAR
    )
    assert change == pytest.approx(200_000_000 * (rate - 0.005), abs=0.1)


def test_a_rate_reform_moves_no_other_tax(supplied):
    _, simulation = supplied
    for variable in UNCHANGED:
        assert np.array_equal(
            values(simulation, variable), values(simulation.baseline, variable)
        ), variable


def test_parameter_and_input(unset):
    system = unset.baseline.tax_benefit_system
    rate = system.parameters.get_child(RATE)
    for year in (2015, 2026, 2027, 2030):
        assert rate(f"{year}-01-01") == 0.005
    # The share of receipts that firms in the table pay is unknown, so there
    # is no receipts series to compare the tax with.
    children = system.parameters.gov.hmrc.stamp_taxes_on_shares.children
    assert set(children) == {"rate", "higher_rate", "bearer_instruments"}
    variable = system.variables[INPUT]
    assert variable.entity.key == "firm"
    assert variable.hidden_input
    assert variable.default_value == 0
    assert "firms in the firm table" in system.variables[TAX].documentation
