"""Gate for diverted profits tax and the corporation tax charge on unassessed
transfer pricing profits that replaces it.

Both read one input, firm_diverted_profits, which defaults to 0. Finance Act
2026 s.46(2) switches by when the accounting period begins, and the model's
periods begin on 1 April: 2025-26 is the last diverted profits tax year and
2026-27 the first year of the new charge, with no year charged by both. The
new charge's rate is the corporation tax main rate plus an uplift, so a main
rate reform moves it, but it stays out of corporation_tax.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

ALWAYS = "2015-01-01.2035-12-31"
YEARS = range(2015, 2036)
DPT_YEARS = (2015, 2022, 2023, 2024, 2025)
UTPP_YEARS = (2026, 2027, 2030)
CHECK_YEARS = DPT_YEARS + UTPP_YEARS
DPT = "diverted_profits_tax"
UTPP = "unassessed_transfer_pricing_profits_charge"
CHARGES = (DPT, UTPP)
PROFITS = 10_000_000

# A company with ordinary profits, so other taxes are paid, and the same
# company with diverted profits on top.
COMPANY = {
    "firm_taxable_trading_profit": {year: 1_000_000 for year in YEARS},
    "firm_paybill": {year: 400_000 for year in YEARS},
    "firm_employees": {year: 10 for year in YEARS},
}
WITH_PROFITS = {
    **COMPANY,
    "firm_diverted_profits": {year: PROFITS for year in YEARS},
}


def simulation(firm, reform=None):
    return Simulation(situation={"firms": {"firm": firm}}, reform=reform)


def value(simulation, variable, year):
    return float(np.asarray(simulation.calculate(variable, year), dtype=float)[0])


@pytest.fixture(scope="module")
def unset():
    return simulation(COMPANY)


@pytest.fixture(scope="module")
def supplied():
    return simulation(WITH_PROFITS)


@pytest.mark.parametrize("variable", CHARGES)
@pytest.mark.parametrize("year", CHECK_YEARS)
def test_default_input_gives_zero(unset, variable, year):
    assert value(unset, variable, year) == 0


@pytest.mark.parametrize("year", CHECK_YEARS)
def test_corporation_tax_ignores_the_input(unset, supplied, year):
    assert value(unset, "corporation_tax", year) > 0
    assert value(supplied, "corporation_tax", year) == value(
        unset, "corporation_tax", year
    )


@pytest.mark.parametrize("year", YEARS)
def test_exactly_one_regime_charges_each_year(supplied, year):
    dpt, utpp = (value(supplied, variable, year) for variable in CHARGES)
    assert (dpt > 0) != (utpp > 0)
    assert (dpt > 0) == (year <= 2025)


def test_the_switch_is_not_time_apportioned(supplied):
    # 2025-26 begins 1 April 2025, before 1 January 2026: all at DPT's 31%.
    assert value(supplied, DPT, 2025) == pytest.approx(0.31 * PROFITS)
    assert value(supplied, UTPP, 2025) == 0
    # 2026-27: the 25% main rate plus 6%.
    assert value(supplied, DPT, 2026) == 0
    assert value(supplied, UTPP, 2026) == pytest.approx((0.25 + 0.06) * PROFITS)


def changes(reform):
    reformed = simulation(WITH_PROFITS, reform)
    baseline = reformed.baseline
    return {
        (variable, year): value(reformed, variable, year)
        - value(baseline, variable, year)
        for variable in (*CHARGES, "corporation_tax")
        for year in CHECK_YEARS
    }


def test_a_dpt_rate_reform_moves_only_dpt_before_the_switch():
    moved = changes({"gov.hmrc.diverted_profits_tax.rate": {ALWAYS: 0.4}})
    for (variable, year), change in moved.items():
        if variable == DPT and year in DPT_YEARS:
            expected = (0.4 - (0.25 if year < 2023 else 0.31)) * PROFITS
            assert change == pytest.approx(expected), (variable, year)
        else:
            assert change == 0, (variable, year)


def test_an_uplift_reform_moves_only_the_new_charge():
    path = "gov.hmrc.corporation_tax.unassessed_transfer_pricing_profits.rate_uplift"
    moved = changes({path: {ALWAYS: 0.1}})
    for (variable, year), change in moved.items():
        if variable == UTPP and year in UTPP_YEARS:
            assert change == pytest.approx(0.04 * PROFITS), (variable, year)
        else:
            assert change == 0, (variable, year)


def test_a_main_rate_reform_moves_the_new_charge_not_dpt():
    moved = changes({"gov.hmrc.corporation_tax.main_rate": {ALWAYS: 0.3}})
    for year in DPT_YEARS:
        assert moved[(DPT, year)] == 0, year
        assert moved[(UTPP, year)] == 0, year
    for year in UTPP_YEARS:
        assert moved[(DPT, year)] == 0, year
        assert moved[(UTPP, year)] == pytest.approx(0.05 * PROFITS), year


def test_keeping_dpt_in_force_swaps_the_regimes():
    reformed = simulation(
        WITH_PROFITS, {"gov.hmrc.diverted_profits_tax.in_force": {ALWAYS: True}}
    )
    for year in UTPP_YEARS:
        assert value(reformed, DPT, year) == pytest.approx(0.31 * PROFITS), year
        assert value(reformed, UTPP, year) == 0, year
