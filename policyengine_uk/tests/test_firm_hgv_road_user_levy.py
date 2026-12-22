"""Gate for the heavy goods vehicle road user levy.

firm_hgv_road_user_levy is the count of vehicles in each weight band and Euro
6 class times the yearly rate (HGV Road User Levy Act 2013 Sch 1 para 5). Its
six inputs default to 0, so with them unset the levy is 0 and nothing else may
move, even under a reform to every rate. A reform to one rate moves only the
levy, by exactly the vehicles in its cell times the change in the rate.

These tests hold whether or not firm_hgv_road_user_levy has been added to
firm_tax and firm_only_tax: they compare the totals only where no firm
supplies a vehicle.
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
BANDS = ("band_a", "band_b", "band_c")
CLASSES = ("euro_6", "not_euro_6")
CELLS = [(emissions_class, band) for emissions_class in CLASSES for band in BANDS]
LEVY = "firm_hgv_road_user_levy"
TOTALS = ("firm_tax", "firm_only_tax")

# Yearly rates read at 30 April, by fiscal year (2027-28 announced).
RATES = {
    2024: {"euro_6": (150, 360, 576), "not_euro_6": (195, 468, 749)},
    2025: {"euro_6": (155, 373, 597), "not_euro_6": (202, 485, 776)},
    2026: {"euro_6": (161, 387, 619), "not_euro_6": (209, 503, 804)},
    2027: {"euro_6": (168, 405, 647), "not_euro_6": (219, 526, 841)},
}


def input_name(emissions_class, band):
    return f"firm_hgv_levy_vehicles_{band}_{emissions_class}"


def rate_path(emissions_class, band):
    return f"gov.dft.hgv_road_user_levy.yearly_rate.{emissions_class}.{band}"


def rate(year, emissions_class, band):
    return RATES[year][emissions_class][BANDS.index(band)]


# A distinct count in every cell, so a rate read for the wrong cell cannot
# give the right answer.
VEHICLES = {cell: index + 1 for index, cell in enumerate(CELLS)}
REFORMED_CELL = ("not_euro_6", "band_b")
REFORM = {rate_path(*REFORMED_CELL): {ALWAYS: 1_000}}
EVERY_RATE_REFORM = {rate_path(*cell): {ALWAYS: 1_000} for cell in CELLS}
YEARS = (2023, *RATES)

FIRMS_WITHOUT_VEHICLES = {
    "company": {
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 10},
        "firm_standard_rated_supplies": {YEAR: 2_000_000},
    },
    "van_operator": {"firm_light_goods_vehicles": {YEAR: 10}},
}
FIRMS_WITH_VEHICLES = {
    "haulier": {
        input_name(*cell): {year: count for year in YEARS}
        for cell, count in VEHICLES.items()
    },
    "negative": {
        input_name(*cell): {year: -count for year in YEARS}
        for cell, count in VEHICLES.items()
    },
}


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def expected_levy(year):
    return sum(count * rate(year, *cell) for cell, count in VEHICLES.items())


# Parameters


def test_rates_by_fiscal_year():
    parameters = CountryTaxBenefitSystem().parameters
    for year in RATES:
        for cell in CELLS:
            stored = parameters.get_child(rate_path(*cell))(f"{year}-01-01")
            assert stored == rate(year, *cell), (year, cell)


# With the inputs unset


@pytest.fixture(scope="module")
def unset():
    return Simulation(
        situation={"firms": FIRMS_WITHOUT_VEHICLES}, reform=EVERY_RATE_REFORM
    )


def test_levy_is_zero_with_the_inputs_unset(unset):
    assert values(unset.baseline, LEVY).tolist() == [0, 0]
    assert values(unset, LEVY).tolist() == [0, 0]


@pytest.mark.parametrize("variable", TOTALS)
def test_a_reform_leaves_totals_unchanged_with_the_inputs_unset(unset, variable):
    baseline = values(unset.baseline, variable)
    assert baseline.sum() > 0
    assert np.array_equal(values(unset, variable), baseline)


def test_a_reform_leaves_the_weighted_change_at_zero_with_the_inputs_unset(unset):
    """firm_tax_change_total is 0 in any situation, so call its helper."""
    firms = _firms(unset)
    assert firms is not None and firms.count == len(FIRMS_WITHOUT_VEHICLES)
    for variable in ("firm_only_tax", LEVY):
        change = _weighted_change(firms, _firms(unset.baseline), variable, YEAR)
        assert change == 0, variable


# With vehicles, beside a household


@pytest.fixture(scope="module")
def hauliers():
    return Simulation(
        situation={
            "people": {
                "driver": {"age": {YEAR: 40}, "employment_income": {YEAR: 40_000}}
            },
            "benunits": {"benunit": {"members": ["driver"]}},
            "households": {"household": {"members": ["driver"]}},
            "firms": FIRMS_WITH_VEHICLES,
        },
        reform=REFORM,
    )


@pytest.mark.parametrize("year", sorted(RATES))
def test_levy_is_vehicles_times_the_rate(hauliers, year):
    assert values(hauliers.baseline, LEVY, year) == pytest.approx(
        [expected_levy(year), 0]
    )


def test_2023_is_not_modelled(hauliers):
    assert values(hauliers.baseline, LEVY, 2023).tolist() == [0, 0]
    assert values(hauliers, LEVY, 2023).tolist() == [0, 0]


def test_a_reform_to_one_rate_moves_the_levy_by_its_cell_only(hauliers):
    change = values(hauliers, LEVY) - values(hauliers.baseline, LEVY)
    vehicles = VEHICLES[REFORMED_CELL]
    assert change == pytest.approx([vehicles * (1_000 - rate(YEAR, *REFORMED_CELL)), 0])


@pytest.mark.parametrize(
    "variable",
    ("vehicle_excise_duty", "gov_tax", "household_tax", "household_net_income"),
)
def test_a_reform_moves_no_household_variable(hauliers, variable):
    assert np.array_equal(
        values(hauliers, variable), values(hauliers.baseline, variable)
    )


@pytest.mark.parametrize("cell", CELLS)
def test_inputs_are_hidden_firm_year_inputs_defaulting_to_zero(cell):
    variable = CountryTaxBenefitSystem().variables[input_name(*cell)]
    assert variable.entity.key == "firm"
    assert variable.definition_period == "year"
    assert variable.hidden_input
    assert not variable.formulas
    assert variable.value_type is float
    assert variable.default_value == 0
