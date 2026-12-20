"""Gate for vehicle excise duty on the vans registered in a firm's name.

firm_vehicle_excise_duty is firm_light_goods_vehicles times the annual light
goods vehicle rate (Vehicle Excise and Registration Act 1994 Sch 1 para
1J(a)). The count defaults to 0, so with it unset nothing may move, even under
a reform to the rate. Household vehicle excise duty is charged on cars only, so
a reform to the van rate may not move it.

These tests hold whether or not firm_vehicle_excise_duty has been added to
firm_tax and firm_only_tax: they compare the totals only where no firm supplies
a van.
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
PATH = "gov.dft.vehicle_excise_duty.light_goods_vehicle_rate"
REFORM = {PATH: {ALWAYS: 1_000}}
RATES = {2023: 320, 2024: 335, 2025: 345, 2026: 360, 2027: 375}
VANS = [10, 1.5, 0, -10]
TOTALS = ("firm_tax", "firm_only_tax")

FIRMS_WITHOUT_VANS = {
    "company": {
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 10},
        "firm_standard_rated_supplies": {YEAR: 2_000_000},
    },
    "sole_trader": {
        "firm_legal_form": {YEAR: "SOLE_TRADER"},
        "firm_taxable_trading_profit": {YEAR: 60_000},
    },
}
FIRMS_WITH_VANS = {
    f"firm_{index}": {
        "firm_light_goods_vehicles": {year: vans for year in (2022, *RATES)}
    }
    for index, vans in enumerate(VANS)
}
# A household with a car at the standard rate, beside the firms with vans.
CAR_OWNER = {
    "age": {YEAR: 40},
    "car_first_registration_date": {YEAR: "2022-05-01"},
    "car_co2_emissions": {YEAR: 100},
    "car_list_price": {YEAR: 25_000},
}


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


# With the count unset


@pytest.fixture(scope="module")
def unset():
    return Simulation(situation={"firms": FIRMS_WITHOUT_VANS}, reform=REFORM)


def test_duty_is_zero_with_the_count_unset(unset):
    assert values(unset.baseline, "firm_vehicle_excise_duty").tolist() == [0, 0]
    assert values(unset, "firm_vehicle_excise_duty").tolist() == [0, 0]


@pytest.mark.parametrize("variable", TOTALS)
def test_a_rate_reform_leaves_totals_unchanged_with_the_count_unset(unset, variable):
    baseline = values(unset.baseline, variable)
    assert baseline.sum() > 0
    assert np.array_equal(values(unset, variable), baseline)


def test_a_rate_reform_leaves_the_weighted_change_at_zero_with_the_count_unset(unset):
    """firm_tax_change_total is 0 in any situation, so call its helper."""
    firms = _firms(unset)
    assert firms is not None and firms.count == len(FIRMS_WITHOUT_VANS)
    for variable in ("firm_only_tax", "firm_vehicle_excise_duty"):
        change = _weighted_change(firms, _firms(unset.baseline), variable, YEAR)
        assert change == 0, variable


# With vans, beside a household with a car


@pytest.fixture(scope="module")
def vans():
    return Simulation(
        situation={
            "people": {"owner": CAR_OWNER},
            "benunits": {"benunit": {"members": ["owner"]}},
            "households": {"household": {"members": ["owner"]}},
            "firms": FIRMS_WITH_VANS,
        },
        reform=REFORM,
    )


@pytest.mark.parametrize("year", sorted(RATES))
def test_duty_is_vans_times_the_rate(vans, year):
    rate = RATES[year]
    assert values(vans.baseline, "firm_vehicle_excise_duty", year) == pytest.approx(
        [10 * rate, 1.5 * rate, 0, 0]
    )


def test_years_before_2023_are_not_modelled(vans):
    assert values(vans.baseline, "firm_vehicle_excise_duty", 2022).tolist() == [0] * 4
    assert values(vans, "firm_vehicle_excise_duty", 2022).tolist() == [0] * 4


def test_a_rate_reform_moves_the_duty(vans):
    change = values(vans, "firm_vehicle_excise_duty") - values(
        vans.baseline, "firm_vehicle_excise_duty"
    )
    assert change == pytest.approx([10 * 640, 1.5 * 640, 0, 0])


@pytest.mark.parametrize(
    "variable",
    (
        "car_vehicle_excise_duty",
        "vehicle_excise_duty",
        "gov_tax",
        "household_tax",
        "household_net_income",
    ),
)
def test_a_rate_reform_moves_no_household_variable(vans, variable):
    assert np.array_equal(values(vans, variable), values(vans.baseline, variable))


def test_the_household_pays_duty_on_its_car(vans):
    """So the comparison above is not of zero with zero."""
    assert values(vans.baseline, "vehicle_excise_duty").tolist() == [200]


# Parameters


def test_rates_by_fiscal_year():
    parameter = CountryTaxBenefitSystem().parameters.get_child(PATH)
    assert {year: parameter(f"{year}-01-01") for year in RATES} == RATES
