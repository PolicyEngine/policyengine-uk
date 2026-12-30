"""Compare each English home with the 2026 bands in its entry year's prices."""

import math

import numpy as np
import pandas as pd
import pytest

from policyengine_core.reforms import Reform

from policyengine_uk import Microsimulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.model_api import YEAR, Household, Variable
from policyengine_uk.system import system
from policyengine_uk.tests.test_high_value_council_tax_surcharge_additional_home import (
    from_dataset,
    from_situation,
    house_price_reform,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def charges(values, entered, year, path, additional):
    facts = {
        "region": ["LONDON"] * len(values),
        "tenure_type": ["OWNED_OUTRIGHT"] * len(values),
        "main_residence_value": values,
    }
    if additional:
        facts["additional_home_value"] = values
        facts["additional_home_country"] = ["ENGLAND"] * len(values)
    sim = from_situation(facts, house_price_reform(path), entered)
    return sim.calculate("high_value_council_tax_surcharge", year)


@pytest.mark.parametrize("additional", [False, True])
@pytest.mark.parametrize(
    "entered, year, path, values, expected",
    [
        # No growth from zero. £900,000 is below the 2028 first band.
        (2027, 2028, {2027: 0, 2028: 1.2}, [900_000], [0]),
        # £2m * 112132703 / 110000049 is strictly between these pence.
        (
            2028,
            2028,
            {2026: 1.10000049, 2028: 1.12132703},
            [2_038_775.51, 2_038_775.52],
            [0, 2_500],
        ),
        # Just below the £3.5m band. £3,500 uprated by lagged CPI.
        (2028, 2034, {}, [3_685_074.245365156], [3_949.71]),
        (2027, 2027, {}, [8_000_000], [0]),
        # An index of zero in the charge year too: the published limits.
        (2028, 2028, {2028: 0}, [900_000, 2_000_000], [0, 2_500]),
    ],
)
def test_entry_year_band(entered, year, path, values, expected, additional):
    actual = charges(values, entered, year, path, additional)
    assert actual == pytest.approx(
        [amount * (1 + additional) for amount in expected], abs=0.01
    )


@pytest.mark.parametrize("entered, expected", [(2027, 15_000), (2028, 0)])
def test_a_reform_that_values_homes_comes_before_an_older_entry(entered, expected):
    """£6m is above the top limit. An entry for the year itself still counts."""

    def valued(home):
        class revalued(Variable):
            value_type = float
            entity = Household
            definition_period = YEAR

            def formula_2028(household, period, parameters):
                return np.full(household.count, 6_000_000.0)

        revalued.__name__ = home
        return revalued

    class revaluation(Reform):
        def apply(self):
            self.update_variable(valued("main_residence_value"))
            self.update_variable(valued("additional_home_value"))

    facts = {
        "region": ["LONDON"],
        "tenure_type": ["OWNED_OUTRIGHT"],
        "main_residence_value": [900_000],
        "additional_home_value": [900_000],
        "additional_home_country": ["ENGLAND"],
    }
    sim = from_situation(facts, revaluation, entered)
    charge = sim.calculate("high_value_council_tax_surcharge", 2028)
    assert charge == pytest.approx([expected], abs=0.01)


@pytest.mark.parametrize("additional", [False, True])
def test_falling_index_at_each_limit(additional):
    # Prices fall by a fifth, so the published limits fall by a fifth too.
    limits = [1_600_000, 2_000_000, 2_800_000, 4_000_000]
    values = [limit + delta for limit in limits for delta in (-0.01, 0, 0.01)]
    bands = [0, 2_500, 3_500, 5_000, 7_500]
    expected = [
        charge * (1 + additional)
        for low, high in zip(bands, bands[1:])
        for charge in (low, high, high)
    ]
    actual = charges(values, 2028, 2028, {2026: 1, 2028: 0.8}, additional)
    assert actual == pytest.approx(expected, abs=0.01)


def projected(value, parameters=system.parameters):
    """The years that the model projects from one London home of 2026."""
    home = {
        "household_id": [1],
        "household_weight": 1.0,
        "region": "LONDON",
        "tenure_type": "OWNED_OUTRIGHT",
        "main_residence_value": float(value),
        "rent": 0.0,
        "council_tax": 0.0,
    }
    person = {
        "person_id": [1],
        "person_benunit_id": 1,
        "person_household_id": 1,
        "age": 40,
        "employment_income": 0.0,
    }
    return extend_single_year_dataset(
        UKSingleYearDataset(
            person=pd.DataFrame(person),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(home),
            fiscal_year=2026,
        ),
        parameters,
    )


def charge(dataset, year, reform=None):
    simulation = Microsimulation(dataset=dataset, reform=reform)
    return simulation.calculate("high_value_council_tax_surcharge", year).tolist()


@pytest.mark.parametrize(
    "value_2026, value_2028, expected",
    # £3m in 2028 is about £2.85m in 2026 prices.
    [(0, 3_000_000, 3_500), (3_000_000, 1_500_000, 0)],
)
def test_an_edited_year_of_a_dataset_stands_for_itself(
    value_2026, value_2028, expected
):
    dataset = projected(value_2026)
    dataset.datasets[2028].household["main_residence_value"] = float(value_2028)
    assert charge(dataset, 2028) == [expected]


def test_an_edited_first_year_leaves_the_later_years_alone():
    dataset = projected(3_000_000)
    dataset.datasets[2026].household["main_residence_value"] = 1_500_000.0
    assert dataset.datasets[2026].household["main_residence_value"][0] == 1_500_000
    assert charge(dataset, 2028) == [3_500]


def test_a_home_given_for_a_later_year_only():
    dataset = projected(0)
    home = dataset.datasets[2028].household
    home["additional_home_value"] = 3_000_000.0
    home["additional_home_country"] = "ENGLAND"
    assert charge(dataset, 2028) == [3_500]


@pytest.mark.parametrize("value", [2_000_000, 2_500_000, 3_500_000, 5_000_000])
def test_a_single_projected_year_keeps_the_band(value):
    # The same home with £1 more is in the band without any doubt.
    exact = Microsimulation(dataset=projected(value).datasets[2030])
    above = Microsimulation(dataset=projected(value + 1))
    for year in range(2030, 2039):
        name = "high_value_council_tax_surcharge"
        assert exact.calculate(name, year)[0] == above.calculate(name, year)[0], year


def test_an_edited_home_a_penny_below_the_limit_stays_below():
    # £2,000,000 x 1.12132703 / 1.10000049 = £2,038,775.5100...
    reform = house_price_reform({2026: 1.10000049, 2028: 1.12132703})
    system = Microsimulation(dataset=projected(0), reform=reform).tax_benefit_system
    limit = 2_000_000 * 1.12132703 / 1.10000049
    below = math.floor(limit * 100) / 100
    dataset = projected(0, system.parameters)
    dataset.datasets[2028].household["main_residence_value"] = below
    assert charge(dataset, 2028, reform) == [0]
    dataset.datasets[2028].household["main_residence_value"] = below + 0.01
    assert charge(dataset, 2028, reform) == [2_500]


def test_no_growth_to_a_zero_index_in_a_dataset():
    # The dataset stores each home as nil for 2028. The published limits hold
    # for the values of 2026.
    values = [900_000, 3_500_000, 5_000_000]
    home = {
        "region": ["LONDON"] * 3,
        "tenure_type": ["OWNED_OUTRIGHT"] * 3,
        "main_residence_value": [float(value) for value in values],
    }
    simulation = from_dataset(home, house_price_reform({2028: 0}))
    assert simulation.calculate("high_value_council_tax_surcharge", 2028).tolist() == [
        0,
        5_000,
        7_500,
    ]


def test_a_reform_can_remove_the_highest_limit():
    top = "gov.hmrc.council_tax.high_value_surcharge.amount[4].threshold"
    reform = {top: {"2028-01-01.2100-12-31": math.inf}}
    assert charge(projected(6_000_000), 2028, reform) == [5_000]


def test_one_edit_does_not_erase_other_homes_at_zero_index():
    home = {
        "region": ["LONDON"] * 3,
        "tenure_type": ["OWNED_OUTRIGHT"] * 3,
        "main_residence_value": [900_000.0, 5_000_000.0, 3_500_000.0],
        "additional_home_value": [0.0] * 3,
    }
    sim = from_dataset(home, house_price_reform({2028: 0}))
    sim.set_input("main_residence_value", 2028, np.array([3_000_000.0, 0, 0]))
    actual = sim.calculate("high_value_council_tax_surcharge", 2028)
    assert actual.tolist() == pytest.approx([3_500, 7_500, 5_000], abs=0.01)


@pytest.mark.parametrize("members", [["a", "b"], ["b", "a"]])
def test_formula_index_growth_keeps_the_entry_band(members):
    from policyengine_uk import Simulation

    class main_residence_value(Variable):
        value_type = float
        entity = Household
        definition_period = YEAR

        def __init__(self, baseline_variable=None):
            super().__init__(baseline_variable=baseline_variable)
            self.dtype = np.float64  # Preserve pence as on the original input.

        def formula_2030(household, period, parameters):
            start = parameters("2026-01-01").gov.economic_assumptions.indices.obr
            end = parameters(period).gov.economic_assumptions.indices.obr
            return household("main_residence_value", "2026") * (
                end.house_prices / start.house_prices
            )

    class growth(Reform):
        def apply(self):
            self.update_variable(main_residence_value)

    limits = [2_000_000, 2_500_000, 3_500_000, 5_000_000]
    values = [limit + delta for limit in limits for delta in (-0.01, 0, 0.01)]
    people = {}
    homes = {}
    for i, value in enumerate(values):
        adults = [f"{person}{i}" for person in members]
        for adult in adults:
            people[adult] = {"age": {2026: 40 if adult.startswith("a") else 50}}
        homes[f"home{i}"] = {
            "members": adults,
            "region": {2026: "SOUTH_EAST"},
            "tenure_type": {2026: "OWNED_OUTRIGHT"},
            "main_residence_value": {2026: value},
        }
    sim = Simulation(situation={"people": people, "households": homes}, reform=growth)
    bands = [0, 2_500, 3_500, 5_000, 7_500]
    expected = [
        charge * 1.021**2
        for low, high in zip(bands, bands[1:])
        for charge in (low, high, high)
    ]
    actual = sim.calculate("high_value_council_tax_surcharge", 2030)
    assert actual == pytest.approx(expected, abs=0.01)
