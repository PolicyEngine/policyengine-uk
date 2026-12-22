"""Climate change levy, carbon price support and the UK ETS cost (#3055).

``firm_climate_change_levy_borne`` and ``firm_uk_ets_cost`` are terms of
``firm_borne_tax``, outside ``firm_tax`` and ``firm_only_tax``;
``carbon_price_support`` is a term of ``firm_tax`` and ``firm_only_tax``.
Every new input defaults to 0 (or false), so with the inputs unset nothing may
move, even under a reform to the new rates. ``firm_tax_change_total`` needs a
dataset, so the tests that read it build one.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
FIRM_WEIGHTS = [5.0, 7.0]
NEW_TAXES = (
    "firm_climate_change_levy_borne",
    "carbon_price_support",
    "firm_uk_ets_cost",
)
NEW_INPUTS = (
    "firm_ccl_electricity_kwh",
    "firm_ccl_gas_kwh",
    "firm_ccl_lpg_kg",
    "firm_ccl_other_kg",
    "firm_ccl_reduced_rate_electricity_kwh",
    "firm_ccl_reduced_rate_gas_kwh",
    "firm_ccl_reduced_rate_lpg_kg",
    "firm_ccl_reduced_rate_other_kg",
    "firm_ccl_exempt_electricity_kwh",
    "firm_ccl_exempt_gas_kwh",
    "firm_ccl_exempt_lpg_kg",
    "firm_ccl_exempt_other_kg",
    "firm_cps_gas_kwh",
    "firm_cps_lpg_kg",
    "firm_cps_coal_gj",
    "firm_uk_ets_emissions",
    "firm_uk_ets_free_allocation",
)
TOTALS = ("firm_tax", "firm_only_tax")

CCL = "gov.hmrc.climate_change_levy"
CPS = f"{CCL}.carbon_price_support"
# 2026-27: electricity 0.801p a kWh, gas carbon price support 0.331p a kWh,
# UK ETS carbon price £49.41.
CCL_REFORM = {f"{CCL}.rate.electricity": {ALWAYS: 0.01801}}
CPS_REFORM = {f"{CPS}.rate.gas": {ALWAYS: 0.01331}}
ETS_REFORM = {"gov.desnz.uk_ets.carbon_price": {ALWAYS: 59.41}}
ALL_RATES_REFORM = {
    **CCL_REFORM,
    **CPS_REFORM,
    **ETS_REFORM,
    f"{CCL}.rate.gas": {ALWAYS: 0.02},
    f"{CCL}.rate.lpg": {ALWAYS: 0.05},
    f"{CCL}.rate.other": {ALWAYS: 0.1},
    f"{CCL}.reduced_rate.electricity": {ALWAYS: 0.5},
    f"{CCL}.reduced_rate.gas": {ALWAYS: 0.5},
    f"{CPS}.rate.lpg": {ALWAYS: 0.1},
    f"{CPS}.rate.coal": {ALWAYS: 3},
    f"{CPS}.charged_in.northern_ireland": {ALWAYS: True},
}
CT_REFORM = {"gov.hmrc.corporation_tax.main_rate": {ALWAYS: 0.3}}
CONSUMER_LUMP_SUM = {
    "gov.contrib.policyengine.budget.consumer_incident_tax_change": {ALWAYS: 1}
}
CONSUMER_HALF = {
    "gov.contrib.policyengine.firm_incidence.capital": {ALWAYS: 0.5},
    "gov.contrib.policyengine.firm_incidence.consumer": {ALWAYS: 0.5},
}

# The large company buys 100,000 kWh of electricity, burns 1,000,000 kWh of
# gas in a generating station and emits 1,000 tonnes with 400 free.
ENERGY = {
    "firm_ccl_electricity_kwh": [100_000.0, 0.0],
    "firm_cps_gas_kwh": [1_000_000.0, 0.0],
    "firm_uk_ets_emissions": [1_000.0, 0.0],
    "firm_uk_ets_free_allocation": [400.0, 0.0],
}


def dataset(firm_columns=None) -> UKSingleYearDataset:
    """Two households and two companies: one with 1,000,000 of profits and,
    if ``firm_columns`` supplies them, energy and emissions, and one with
    40,000 of profits."""
    firm = pd.DataFrame(
        {
            "firm_id": [1, 2],
            "firm_weight": FIRM_WEIGHTS,
            "firm_taxable_trading_profit": [1_000_000.0, 40_000.0],
            **(firm_columns or {}),
        }
    )
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [30, 50],
                "employment_income": [20_000.0, 60_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [100.0, 200.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
                "corporate_sector_wealth": [100_000.0, 200_000.0],
            }
        ),
        firm=firm,
        fiscal_year=YEAR,
    )


def values(simulation, variable):
    return np.asarray(simulation.calculate(variable, YEAR), dtype=float)


class NeutraliseNewTaxes(Reform):
    def apply(self):
        for variable in NEW_TAXES:
            self.neutralize_variable(variable)


# With the inputs unset


@pytest.mark.parametrize(
    "reform",
    [None, CCL_REFORM, CPS_REFORM, ETS_REFORM, ALL_RATES_REFORM],
    ids=["no_reform", "ccl", "cps", "ets", "all_rates"],
)
def test_without_new_inputs_nothing_changes(reform):
    """With every new input unset, a reform to the new rates moves neither
    firm total nor the weighted change, and firm_borne_tax is 0."""
    simulation = Microsimulation(dataset=dataset(), reform=reform)
    for sim in (simulation, simulation.baseline):
        assert values(sim, "firm_borne_tax").tolist() == [0, 0]
        for variable in NEW_TAXES:
            assert values(sim, variable).tolist() == [0, 0], variable
    for variable in TOTALS:
        assert (
            values(simulation, variable).tolist()
            == values(simulation.baseline, variable).tolist()
        )
    assert values(simulation, "firm_tax_change_total").tolist() == [0, 0]


@pytest.mark.parametrize("variable", TOTALS)
def test_totals_match_a_system_without_the_new_taxes(variable):
    situation = {
        "firms": {
            "company": {
                "firm_taxable_trading_profit": {YEAR: 1_000_000},
                "firm_paybill": {YEAR: 400_000},
                "firm_employees": {YEAR: 10},
            },
            "generator": {
                "firm_region": {YEAR: "NORTHERN_IRELAND"},
                "firm_taxable_trading_profit": {YEAR: 200_000},
            },
        }
    }
    unset = Simulation(situation=situation)
    without = Simulation(situation=situation, reform=NeutraliseNewTaxes)
    assert values(unset, variable).sum() > 0
    assert np.array_equal(values(unset, variable), values(without, variable))


def test_zero_inputs_leave_the_totals_as_unset_inputs_do():
    unset = Microsimulation(dataset=dataset())
    zeros = Microsimulation(dataset=dataset({name: [0.0, 0.0] for name in NEW_INPUTS}))
    for variable in (*TOTALS, "firm_borne_tax"):
        assert values(zeros, variable).tolist() == values(unset, variable).tolist()


def test_without_new_inputs_a_ct_reform_changes_the_total_as_before():
    """The corporation tax rise alone: 5% x 1,000,000 = 50,000 for the large
    company and 0 for the small one at 19%, weighted 5 x 50,000 = 250,000."""
    simulation = Microsimulation(dataset=dataset(), reform=CT_REFORM)
    assert values(simulation, "firm_tax_change_total") == pytest.approx(
        [250_000, 250_000], abs=0.01
    )


# With the inputs supplied


def test_where_each_new_tax_lands():
    with_inputs = Microsimulation(dataset=dataset(ENERGY))
    without = Microsimulation(dataset=dataset())
    # Climate change levy: 100,000 x 0.801p = 801. UK ETS: 600 x 49.41 =
    # 29,646. Carbon price support: 1,000,000 x 0.331p = 3,310.
    assert values(with_inputs, "firm_climate_change_levy_borne") == pytest.approx(
        [801, 0], abs=0.01
    )
    assert values(with_inputs, "firm_uk_ets_cost") == pytest.approx(
        [29_646, 0], abs=0.01
    )
    # firm_electricity_kwh defaults to firm_ccl_electricity_kwh, so the
    # 100,000 kWh also bear the energy bill levies: 3,272.848 (Renewables
    # Obligation) + 14.63 + 0.63 (operational costs levies) + 44.269 (AAHEDC)
    # = 3,332.377.
    assert values(with_inputs, "firm_energy_levies_borne") == pytest.approx(
        [3_332.377, 0], abs=0.01
    )
    assert values(with_inputs, "firm_borne_tax") == pytest.approx(
        [30_447 + 3_332.377, 0], abs=0.01
    )
    for variable in TOTALS:
        assert values(with_inputs, variable) - values(
            without, variable
        ) == pytest.approx([3_310, 0], abs=0.01)


@pytest.mark.parametrize(
    "reform, change",
    [
        # 100,000 kWh x 1p = 1,000, weighted 5 x 1,000 = 5,000.
        (CCL_REFORM, 5_000),
        # 1,000,000 kWh x 1p = 10,000 of carbon price support, weighted 50,000.
        (CPS_REFORM, 50_000),
        # 600 tonnes x £10 = 6,000, weighted 30,000.
        (ETS_REFORM, 30_000),
    ],
    ids=["ccl", "cps", "ets"],
)
def test_a_rate_rise_reaches_the_change_total(reform, change):
    simulation = Microsimulation(dataset=dataset(ENERGY), reform=reform)
    assert values(simulation, "firm_tax_change_total") == pytest.approx(
        [change, change], abs=0.01
    )


def test_a_ccl_rise_moves_firm_borne_tax_and_not_the_liability_totals():
    simulation = Microsimulation(dataset=dataset(ENERGY), reform=CCL_REFORM)
    change = values(simulation, "firm_borne_tax") - values(
        simulation.baseline, "firm_borne_tax"
    )
    assert change == pytest.approx([1_000, 0], abs=0.01)
    for variable in TOTALS:
        assert (
            values(simulation, variable).tolist()
            == values(simulation.baseline, variable).tolist()
        )


# Double-counting guard


@pytest.mark.parametrize("reform", [CCL_REFORM, ETS_REFORM], ids=["ccl", "ets"])
def test_a_borne_reform_with_the_consumer_lump_sum_raises(reform):
    simulation = Microsimulation(
        dataset=dataset(ENERGY),
        reform={**reform, **CONSUMER_LUMP_SUM, **CONSUMER_HALF},
    )
    with pytest.raises(ValueError, match="consumer_incident_tax_change"):
        simulation.calculate("firm_tax_incidence", YEAR)


# Parameters


def test_carbon_price_support_ends_on_1_april_2028_and_never_in_ni():
    p = CountryTaxBenefitSystem().parameters.gov.hmrc.climate_change_levy
    cps = p.carbon_price_support
    assert cps.rate.gas("2027-01-01") == pytest.approx(0.00331)
    for rate in (cps.rate.gas, cps.rate.lpg, cps.rate.coal):
        assert rate("2028-01-01") == 0
        assert rate("2012-01-01") == 0
    for year in (2013, 2020, 2027):
        assert cps.charged_in.northern_ireland(f"{year}-01-01") is False


def test_climate_change_agreement_shares():
    reduced = CountryTaxBenefitSystem().parameters.gov.hmrc.climate_change_levy
    reduced = reduced.reduced_rate
    shares = {name: getattr(reduced, name)("2026-01-01") for name in reduced.children}
    assert shares == pytest.approx(
        {"electricity": 0.08, "gas": 0.11, "lpg": 0.23, "other": 0.11}
    )


@pytest.mark.parametrize(
    "path, year, amount",
    [
        ("gov.hmrc.climate_change_levy.statistics.receipts", 2024, 1_371_300_000),
        (
            "gov.hmrc.climate_change_levy.carbon_price_support.statistics.receipts",
            2024,
            421_000_000,
        ),
        ("gov.desnz.uk_ets.statistics.auction_income", 2024, 2_521_910_000),
        ("gov.desnz.uk_ets.statistics.auction_income", 2025, 2_786_818_000),
    ],
)
def test_receipts_are_outturn_statistics_outside_the_economy(path, year, amount):
    parameter = CountryTaxBenefitSystem().parameters.get_child(path)
    assert parameter.metadata["economy"] is False
    assert parameter.metadata["reference"]
    assert parameter(f"{year}-01-01") == amount
