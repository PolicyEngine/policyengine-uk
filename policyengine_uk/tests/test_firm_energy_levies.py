"""Energy bill levies borne by firms through their bills.

``firm_energy_levies_borne`` is a term of ``firm_borne_tax``, outside
``firm_tax`` and ``firm_only_tax``. The ``firm_supplier_obligation_*``
variables are memo lines: a licensed supplier's legal obligation, which
customers bear, so no total may add them. Every new input defaults to 0, so with
the new inputs unset nothing may move, even under a reform to a levy rate.
"""

import inspect

import numpy as np
import pandas as pd
import pytest
from policyengine_core.periods import period

from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.utils.energy_levies import (
    bics_tier,
    certificate_hundredths,
    days_in_levy_year,
    whole_certificates,
)

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
FIRM_WEIGHTS = [5.0, 7.0]
MEMO_PREFIX = "firm_supplier_obligation_"
NEW_INPUTS = (
    "firm_electricity_kwh",
    "firm_gas_meter_points",
    "firm_eii_excluded_electricity_share",
    "firm_bics_relevant_electricity_share",
    "firm_cfd_supplier_obligation_rate",
    "firm_capacity_market_charge_rate",
    "firm_fit_levelisation_rate",
    "firm_nuclear_rab_supplier_obligation_rate",
    "firm_eii_support_levy_rate",
    "firm_electricity_supplied_to_customers_kwh",
    "firm_bics_excluded_electricity_supplied_kwh",
    "firm_gas_meter_points_served",
)
TOTALS = ("firm_tax", "firm_only_tax", "firm_borne_tax")

DESNZ = "gov.desnz"
# 2026-27: buy-out price £69.34, CfD operational costs levy £0.1463 per MWh,
# Green Gas Levy 1.046p per meter point per day.
RO_REFORM = {f"{DESNZ}.renewables_obligation.buy_out_price": {ALWAYS: 79.34}}
CFD_REFORM = {
    f"{DESNZ}.contracts_for_difference.operational_costs_levy.rate": {ALWAYS: 1.1463}
}
GGL_REFORM = {f"{DESNZ}.green_gas_levy.rate": {ALWAYS: 0.02046}}
EII_REFORM = {
    f"{DESNZ}.electricity_levy_exemptions.eii.exempt_proportion": {ALWAYS: 0.5}
}
CONSUMER_LUMP_SUM = {
    "gov.contrib.policyengine.budget.consumer_incident_tax_change": {ALWAYS: 1}
}
CONSUMER_HALF = {
    "gov.contrib.policyengine.firm_incidence.capital": {ALWAYS: 0.5},
    "gov.contrib.policyengine.firm_incidence.consumer": {ALWAYS: 0.5},
}

# The first firm buys 100,000 kWh of electricity and has 10 gas meter points;
# it also supplies 1,000,000 kWh to customers and serves 1,000 meter points,
# which must reach no total.
ENERGY = {
    "firm_electricity_kwh": [100_000.0, 0.0],
    "firm_gas_meter_points": [10.0, 0.0],
    "firm_electricity_supplied_to_customers_kwh": [1_000_000.0, 0.0],
    "firm_gas_meter_points_served": [1_000.0, 0.0],
}
# 100 x 0.472 x 69.34 = 3,272.848; 100 x 0.1463 = 14.63; 100 x 0.0063 = 0.63;
# 100 x 0.44269 = 44.269 (AAHEDC); 10 x 1.046p x 365 = 38.179.
LEVIES = 3_272.848 + 14.63 + 0.63 + 44.269 + 38.179


def dataset(firm_columns=None) -> UKSingleYearDataset:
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


def values(simulation, variable, period=YEAR):
    return np.asarray(simulation.calculate(variable, period), dtype=float)


# With the inputs unset


@pytest.mark.parametrize(
    "reform",
    [None, RO_REFORM, CFD_REFORM, GGL_REFORM, EII_REFORM],
    ids=["no_reform", "ro", "cfd", "ggl", "eii"],
)
def test_without_new_inputs_nothing_changes(reform):
    simulation = Microsimulation(dataset=dataset(), reform=reform)
    for sim in (simulation, simulation.baseline):
        assert values(sim, "firm_energy_levies_borne").tolist() == [0, 0]
    for variable in TOTALS:
        assert (
            values(simulation, variable).tolist()
            == values(simulation.baseline, variable).tolist()
        )
    assert values(simulation, "firm_tax_change_total").tolist() == [0, 0]


def test_zero_inputs_leave_the_totals_as_unset_inputs_do():
    unset = Microsimulation(dataset=dataset())
    zeros = Microsimulation(dataset=dataset({name: [0.0, 0.0] for name in NEW_INPUTS}))
    for variable in (*TOTALS, "firm_tax_change_total"):
        assert values(zeros, variable).tolist() == values(unset, variable).tolist()


# With the inputs supplied


def test_levies_are_borne_tax_and_supplier_obligations_reach_no_total():
    with_inputs = Microsimulation(dataset=dataset(ENERGY))
    without = Microsimulation(dataset=dataset())
    assert values(with_inputs, "firm_energy_levies_borne") == pytest.approx(
        [LEVIES, 0], abs=0.01
    )
    assert values(with_inputs, "firm_borne_tax") - values(
        without, "firm_borne_tax"
    ) == pytest.approx([LEVIES, 0], abs=0.01)
    for variable in ("firm_tax", "firm_only_tax"):
        assert (
            values(with_inputs, variable).tolist() == values(without, variable).tolist()
        )
    # The memo lines are positive, yet no total moved by them.
    assert values(with_inputs, f"{MEMO_PREFIX}renewables_obligation") == pytest.approx(
        [32_728.48, 0], abs=0.01
    )
    assert values(with_inputs, f"{MEMO_PREFIX}green_gas_levy") == pytest.approx(
        [3_817.9, 0], abs=0.01
    )


@pytest.mark.parametrize(
    "reform, change",
    [
        # 100 MWh x 0.472 x £10 = 472, weighted 5 x 472 = 2,360.
        (RO_REFORM, 2_360),
        # 100 MWh x £1 = 100, weighted 500.
        (CFD_REFORM, 500),
        # 10 x 1p x 365 = 36.50, weighted 182.50.
        (GGL_REFORM, 182.5),
    ],
    ids=["ro", "cfd", "ggl"],
)
def test_a_levy_rise_reaches_the_change_total(reform, change):
    simulation = Microsimulation(dataset=dataset(ENERGY), reform=reform)
    assert values(simulation, "firm_tax_change_total") == pytest.approx(
        [change, change], abs=0.01
    )


def test_a_levy_reform_with_the_consumer_lump_sum_raises():
    """The double-count guard acts only where consumers bear a share."""
    simulation = Microsimulation(
        dataset=dataset(ENERGY),
        reform={**RO_REFORM, **CONSUMER_LUMP_SUM, **CONSUMER_HALF},
    )
    with pytest.raises(ValueError, match="consumer_incident_tax_change"):
        simulation.calculate("firm_tax_incidence", YEAR)


def test_the_consumer_guard_needs_a_positive_consumer_share():
    """At the default incidence (capital 1, consumer 0) the levy change falls on
    shareholders, so the consumer lump sum counts nothing twice."""
    simulation = Microsimulation(
        dataset=dataset(ENERGY), reform={**RO_REFORM, **CONSUMER_LUMP_SUM}
    )
    # The household weighted total is the change of 2,360.
    incidence = simulation.calculate("firm_tax_incidence", YEAR)
    assert incidence.sum() == pytest.approx(2_360, abs=0.1)


def test_the_climate_change_levy_input_alone_charges_no_bill_levies():
    """Only firm_ccl_electricity_kwh supplied: it may be a supply that bears no
    bill levies, such as one by private wire."""
    ccl_only = Microsimulation(
        dataset=dataset({"firm_ccl_electricity_kwh": [100_000.0, 0.0]})
    )
    assert values(ccl_only, "firm_electricity_kwh").tolist() == [0, 0]
    assert values(ccl_only, "firm_energy_levies_borne").tolist() == [0, 0]
    # The climate change levy, 100,000 x 0.801p.
    assert values(ccl_only, "firm_borne_tax") == pytest.approx([801, 0], abs=0.01)


def test_household_results_do_not_move():
    with_inputs = Microsimulation(
        dataset=dataset({**ENERGY, "firm_ccl_electricity_kwh": [100_000.0, 0.0]})
    )
    without = Microsimulation(dataset=dataset())
    for variable in ("household_net_income", "household_tax", "gov_tax"):
        assert (
            values(with_inputs, variable).tolist() == values(without, variable).tolist()
        ), variable


def test_a_negative_ni_public_service_obligation_is_a_refund():
    refund = {
        "gov.uregni.public_service_obligation.rate": {ALWAYS: -6.82},
    }
    ni = dataset(ENERGY)
    ni.household = ni.household.assign(region="NORTHERN_IRELAND")
    firm = ni.firm.assign(firm_region="NORTHERN_IRELAND")
    ni = UKSingleYearDataset(
        person=ni.person,
        benunit=ni.benunit,
        household=ni.household,
        firm=firm,
        fiscal_year=YEAR,
    )
    simulation = Microsimulation(dataset=ni, reform=refund)
    # 100 MWh x -6.82 = -682.
    assert values(
        simulation, "firm_ni_public_service_obligation_borne"
    ) == pytest.approx([-682, 0], abs=0.01)


# Memo guard


def _components(system, name, seen):
    variable = system.variables[name]
    for attribute in ("adds", "subtracts"):
        terms = getattr(variable, attribute, None) or []
        if isinstance(terms, str):
            continue  # a parameter path, not a list of variables
        for term in terms:
            if term in system.variables and term not in seen:
                seen.add(term)
                _components(system, term, seen)
    return seen


def test_no_aggregate_adds_a_supplier_obligation():
    system = CountryTaxBenefitSystem()
    memos = {name for name in system.variables if name.startswith(MEMO_PREFIX)}
    assert len(memos) == 4
    for name in system.variables:
        reached = _components(system, name, set())
        assert not reached & memos, name


@pytest.mark.parametrize(
    "variable",
    ["firm_tax_change_total", "firm_tax_incidence", "firm_borne_tax"],
)
def test_change_and_incidence_formulas_do_not_read_a_supplier_obligation(
    variable,
):
    module = inspect.getmodule(CountryTaxBenefitSystem().variables[variable])
    assert MEMO_PREFIX not in inspect.getsource(module)


def test_energy_levies_are_a_borne_tax_term():
    system = CountryTaxBenefitSystem()
    assert "firm_energy_levies_borne" in system.variables["firm_borne_tax"].adds
    for total in ("firm_tax", "firm_only_tax"):
        assert "firm_energy_levies_borne" not in _components(system, total, set())


# Parameters


@pytest.mark.parametrize(
    "path, year, amount",
    [
        ("cfd_supplier_obligation_income", 2023, 1_864_000_000),
        ("cfd_supplier_obligation_income", 2025, 2_924_000_000),
        ("capacity_market_supplier_income", 2025, 1_620_000_000),
        ("nuclear_rab_income", 2025, 361_000_000),
        ("fit_scheme_value", 2024, 1_840_000_000),
        ("fit_payments", 2025, 2_080_000_000),
    ],
)
def test_levy_statistics_are_outside_the_economy(path, year, amount):
    parameter = CountryTaxBenefitSystem().parameters.get_child(
        f"{DESNZ}.energy_levies.statistics.{path}"
    )
    assert parameter.metadata["economy"] is False
    assert parameter(f"{year}-01-01") == amount


def test_unpublished_years_carry_the_last_value():
    p = CountryTaxBenefitSystem().parameters.gov.desnz
    ro = p.renewables_obligation
    assert ro.buy_out_price("2027-06-01") == ro.buy_out_price("2026-06-01") == 69.34
    # The Green Gas Levy rate is published to 2027-28, 1.047p a day.
    assert p.green_gas_levy.rate("2027-06-01") == 0.01047
    assert p.green_gas_levy.rate("2028-06-01") == 0.01047


@pytest.mark.parametrize(
    "year, days",
    [(2020, 0), (2021, 122), (2022, 365), (2023, 366), (2026, 365), (2027, 366)],
)
def test_green_gas_levy_days_start_on_30_november_2021(year, days):
    """30 November, then 31 + 31 + 28 + 31 days, is 122 in 2021-22."""
    first_day = CountryTaxBenefitSystem().parameters.gov.desnz.green_gas_levy.first_day
    assert first_day("2021-04-30") == [2021, 11, 30]
    assert days_in_levy_year(period(year), first_day("2021-04-30")) == days


def test_the_first_green_gas_levy_year_charges_only_its_own_days():
    """At a made-up rate of £1 a day, 10 meters bear 10 x 122 = 1,220 in
    2021-22. At the rates in law they bear 10 x 122 x 0.484p = 5.9048 in
    2021-22 and 10 x 365 x 0.576p = 21.024 in 2022-23."""
    one_pound = {f"{DESNZ}.green_gas_levy.rate": {ALWAYS: 1.0}}
    firm = {
        "firm_gas_meter_points": {year: 10 for year in (2020, 2021, 2022)},
        "firm_gas_meter_points_served": {year: 100 for year in (2020, 2021, 2022)},
    }
    situation = {"people": {"person": {}}, "firms": {"firm": firm}}
    levied = Simulation(situation=situation, reform=one_pound)
    baseline = Simulation(situation=situation)
    in_law = {2020: 0, 2021: 5.9048, 2022: 21.024}
    for year, days in ((2020, 0), (2021, 122), (2022, 365)):
        assert levied.calculate("firm_green_gas_levy_borne", year) == [10 * days]
        memo = f"{MEMO_PREFIX}green_gas_levy"
        assert levied.calculate(memo, year) == [100 * days]
        assert baseline.calculate("firm_green_gas_levy_borne", year) == pytest.approx(
            [in_law[year]], abs=0.0001
        )


def test_eii_exemption_rises_to_100_percent_from_2024_25():
    eii = CountryTaxBenefitSystem().parameters.gov.desnz
    eii = eii.electricity_levy_exemptions.eii.exempt_proportion
    assert eii("2023-06-01") == 0.85
    assert eii("2024-06-01") == 1


# Rounding and thresholds, against whole-number arithmetic

MILLIONTHS = np.arange(1_000_001, dtype=np.int64)
SHARES = (MILLIONTHS / 1_000_000).astype(np.float32)


@pytest.mark.parametrize("percent", [85, 100])
def test_every_millionth_of_a_share_rounds_as_the_certificate_does(percent):
    # n millionths x percent% is n x percent / 1,000,000 hundredths.
    expected = (MILLIONTHS * percent + 500_000) // 1_000_000
    hundredths = certificate_hundredths(SHARES, percent / 100)
    assert (hundredths.astype(np.int64) == expected).all()


@pytest.mark.parametrize("certified", [0, 42, 50, 99, 100])
def test_every_millionth_of_a_share_has_its_bics_tier(certified):
    bics = CountryTaxBenefitSystem().parameters.gov.desnz
    bics = bics.electricity_levy_exemptions.bics("2027-06-01")
    remainder = 100 - certificate_hundredths(np.float32([certified / 100]))
    assert remainder.tolist() == [100 - certified]
    # 25% and 50% of a remainder of r hundredths are 2,500r and 5,000r millionths.
    half = MILLIONTHS > 2_500 * (100 - certified)
    full = MILLIONTHS >= 5_000 * (100 - certified)
    expected = np.where(full, 1, np.where(half, 0.5, 0))
    assert (bics_tier(SHARES, remainder, bics) == expected).all()


@pytest.mark.parametrize("level", [472, 184, 369, 143])
def test_every_whole_kwh_to_a_million_rounds_to_whole_certificates(level):
    # n kWh x level / 1,000 per MWh is n x level / 1,000,000 certificates.
    expected = (MILLIONTHS * level + 500_000) // 1_000_000
    certificates = whole_certificates(MILLIONTHS.astype(np.float32), level / 1_000)
    assert (certificates == expected).all()
