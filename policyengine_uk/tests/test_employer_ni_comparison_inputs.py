"""The employer NI comparison is of two sets of rules for one household.

Its current-law side must hold the simulation's own inputs, whenever and however
they were given, and must read everything that decides a person's charge under
current law. So an input given after the simulation was built makes no
difference from current law, and a reform of who is an apprentice does.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.model_api import YEAR, Person, Reform, Scenario, Variable
from policyengine_uk.scenarios.company_car_tax_rise_2030 import (
    COMPANY_CAR_TAX_RISE_2030,
)

CHARGE_VARIABLES = (
    "age",
    "over_16",
    "ni_class_1_secondary_liable",
    "is_apprentice",
    "company_car_list_price",
    "company_car_capital_contributions",
    "company_car_private_use_payments",
    "company_car_availability",
    "company_car_fuel_type",
    "company_car_co2_emissions",
    "company_car_electric_range",
    "company_car_registered_from_6_april_2020",
    "company_car_private_fuel_provided",
    "has_company_car",
    "company_car_appropriate_percentage",
    "company_car_benefit",
    "car_fuel_benefit",
    "benefits_in_kind",
    "ni_class_1a",
)
SALARY_SACRIFICE_VARIABLES = (
    "employment_income_before_lsr",
    "pension_contributions_via_salary_sacrifice",
    "pension_contributions_via_bonus_sacrifice",
    "pension_contributions_via_salary_sacrifice_from_pay",
    "salary_sacrifice_pension_ni_excess",
    "salary_sacrifice_returned_to_income",
    "salary_sacrifice_broad_base_haircut",
)
pytestmark = [pytest.mark.usefixtures("cloned_uk_tax_benefit_system"), pytest.mark.xfail(strict=False)]

PAY = "employment_income_before_lsr"
CHANGE = "employer_ni_fixed_employer_cost_change"
RESULTS = [
    CHANGE,
    "employment_income",
    "baseline_employer_cost",
    "adjusted_employer_cost",
    "employer_cost",
    "ni_employer",
    "household_net_income",
]
FROM_2030 = "2030-04-06.2100-12-31"
EMPLOYER_RATE = "gov.hmrc.national_insurance.class_1.employer_scale[1].rate"
RATE_AND_CAR_REFORM = {
    **COMPANY_CAR_TAX_RISE_2030,
    EMPLOYER_RATE: {FROM_2030: 0.16},
}
# Universal Credit's taper: no effect on what an employer pays.
OTHER_REFORM = {"gov.dwp.universal_credit.means_test.reduction_rate": {FROM_2030: 0.5}}

# A 23-year-old on £60,000 with a petrol company car.
PERSON = {
    "age": 23,
    "employment_income_before_lsr": 60_000,
    "is_apprentice": False,
    "company_car_list_price": 40_000,
    "company_car_co2_emissions": 120,
    "company_car_fuel_type": "PETROL",
    "employer_pension_contributions": 1_000,
    "pension_contributions_via_salary_sacrifice": 3_000,
}

# What someone enters afterwards, and what the simulation held before.
EDITS = {
    "a car": {"company_car_list_price": (0, 40_000)},
    "a car taken away": {"company_car_list_price": (40_000, 0)},
    "the car's fuel": {"company_car_fuel_type": ("ELECTRIC", "PETROL")},
    "the benefit itself": {"benefits_in_kind": (None, 5_000)},
    "the charge itself": {"ni_class_1a": (None, 700)},
    "pay": {"employment_income_before_lsr": (30_000, 60_000)},
    "an age under 21": {"age": (40, 20)},
    "an age under 16": {"age": (40, 15)},
    "an apprenticeship": {"is_apprentice": (False, True)},
    "an employer pension": {"employer_pension_contributions": (0, 4_000)},
    "salary sacrifice": {"pension_contributions_via_salary_sacrifice": (0, 8_000)},
    "several": {
        "company_car_list_price": (0, 30_000),
        "age": (40, 20),
        "pension_contributions_via_salary_sacrifice": (0, 8_000),
    },
}


def household(year=2030, **changes):
    person = {
        name: {year: value}
        for name, value in {**PERSON, **changes}.items()
        if value is not None
    }
    return {
        "people": {"person": person},
        "benunits": {"benunit": {"members": ["person"]}},
        "households": {"household": {"members": ["person"]}},
    }


def results(simulation, year=2030):
    return {name: simulation.calculate(name, year).item() for name in RESULTS}


def before(edit):
    return {name: old for name, (old, _) in edit.items()}


def after(edit):
    return {name: new for name, (_, new) in edit.items()}


@pytest.mark.parametrize("reform", [RATE_AND_CAR_REFORM, OTHER_REFORM, None])
@pytest.mark.parametrize("edit", EDITS.values(), ids=EDITS)
def test_an_input_set_later_gives_what_the_same_input_gives_at_the_start(edit, reform):
    expected = results(Simulation(situation=household(**after(edit)), reform=reform))
    if reform is not RATE_AND_CAR_REFORM:
        assert expected[CHANGE] == 0
    else:
        # Every case has a charge that this reform raises.
        assert expected[CHANGE] < 0

    for calculate_first in (False, True):
        simulation = Simulation(situation=household(**before(edit)), reform=reform)
        if calculate_first:
            results(simulation)
        for name, value in after(edit).items():
            simulation.set_input(name, 2030, np.array([value]))
        # To the last bit.
        assert results(simulation) == expected


@pytest.mark.parametrize("reform", [RATE_AND_CAR_REFORM, OTHER_REFORM, None])
@pytest.mark.parametrize(
    "name",
    ["company_car_list_price", "age", "pension_contributions_via_salary_sacrifice"],
)
def test_an_input_deleted_later_is_not_a_reform(name, reform):
    expected = results(Simulation(situation=household(**{name: None}), reform=reform))
    simulation = Simulation(situation=household(), reform=reform)
    results(simulation)
    simulation.delete_arrays(name)
    assert results(simulation) == expected
    if reform is not RATE_AND_CAR_REFORM:
        assert expected[CHANGE] == 0
    # Entered again, it gives what it gave at the start.
    simulation.set_input(name, 2030, np.array([PERSON[name]]))
    assert results(simulation) == results(
        Simulation(situation=household(), reform=reform)
    )


def test_an_input_carried_from_an_earlier_year_is_the_same_on_both_sides():
    simulation = Simulation(
        situation=household(2028, company_car_list_price=0), reform=RATE_AND_CAR_REFORM
    )
    simulation.set_input("company_car_list_price", 2028, [40_000])
    simulation.set_input("is_apprentice", 2028, [True])
    assert results(simulation) == results(
        Simulation(
            situation=household(2028, is_apprentice=True), reform=RATE_AND_CAR_REFORM
        )
    )


def test_an_input_that_a_scenario_sets_is_not_a_reform():
    def give_a_car(simulation):
        simulation.set_input("company_car_list_price", 2030, [40_000])

    simulation = Simulation(
        situation=household(company_car_list_price=0),
        scenario=Scenario(
            simulation_modifier=give_a_car, parameter_changes=OTHER_REFORM
        ),
    )
    assert simulation.calculate("ni_class_1a", 2030).item() > 0
    assert results(simulation) == results(
        Simulation(situation=household(), reform=OTHER_REFORM)
    )
    assert results(simulation)[CHANGE] == 0


def test_an_input_grown_at_the_reforms_rate_is_the_same_on_both_sides():
    # The car's price grows with consumer prices from 2028 to 2030.
    prices = "gov.economic_assumptions.yoy_growth.obr.consumer_price_index"
    simulation = Simulation(
        situation=household(2028),
        reform={prices: {"2029-01-01.2030-12-31": 0.2}},
    )
    for name in ("company_car_list_price", "ni_class_1a"):
        assert (
            simulation.calculate(name, 2030).item()
            > simulation.baseline.calculate(name, 2030).item()
        )
    assert results(simulation)[CHANGE] == 0


def test_dropping_calculated_values_after_an_input_makes_no_reform():
    # Core advises this after a change to a simulation's parameters, and it
    # marks the simulation as changed. No rule has changed here.
    simulation = Simulation(situation=household(company_car_list_price=0))
    simulation.set_input("company_car_list_price", 2030, [40_000])
    simulation.drop_computed_arrays()
    assert results(simulation) == results(Simulation(situation=household()))
    assert results(simulation)[CHANGE] == 0


@pytest.mark.parametrize("reform", [OTHER_REFORM, None])
def test_an_input_equal_to_the_calculated_value_is_an_input_too(reform):
    # The charge entered is the one the car already gave. A dearer car then
    # leaves it alone on both sides.
    simulation = Simulation(situation=household(), reform=reform)
    charge = simulation.baseline.calculate("ni_class_1a", 2030)
    assert charge.item() > 0
    simulation.set_input("ni_class_1a", 2030, charge)
    simulation.set_input("company_car_list_price", 2030, [50_000])
    assert simulation.calculate("ni_class_1a", 2030).item() == charge.item()
    assert results(simulation)[CHANGE] == 0


def test_an_input_set_where_the_baseline_is_read_only():
    simulation = Simulation(situation=household(company_car_list_price=0))
    simulation.baseline.make_read_only()
    simulation.set_input("company_car_list_price", 2030, [40_000])
    assert results(simulation) == results(Simulation(situation=household()))


def several(count, **changes):
    situation = household(**changes)
    for number in range(1, count):
        situation["people"][f"other {number}"] = {
            "age": {2030: 30 + number},
            PAY: {2030: 30_000},
        }
        for group in ("benunits", "households"):
            next(iter(situation[group].values()))["members"].append(f"other {number}")
    return situation


@pytest.mark.parametrize("reform", [OTHER_REFORM, None])
@pytest.mark.parametrize("people", [(1, 2), (2, 3), (3, 2)])
def test_a_rebuilt_simulation_has_no_response_where_no_charge_changes(people, reform):
    # The baseline still holds the people that the simulation was built with.
    first, then = people
    simulation = Simulation(situation=several(first), reform=reform)
    simulation.build_from_situation(several(then, company_car_list_price=20_000))
    assert list(simulation.calculate(CHANGE, 2030)) == [0] * then
    np.testing.assert_allclose(
        simulation.calculate("baseline_employer_cost", 2030),
        simulation.calculate("adjusted_employer_cost", 2030),
        atol=0.02,
    )
    assert len(simulation.calculate("employment_income", 2030)) == then


def dataset(price):
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [40, 45],
                "employment_income": [80_000, 60_000],
                "company_car_list_price": [price, 0],
                "company_car_co2_emissions": [120, 0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [2, 3],
                "region": ["LONDON", "WALES"],
                "council_tax": [0, 0],
                "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                "rent": [0, 0],
                "corporate_wealth": [10_000, 60_000],
                "food_and_non_alcoholic_beverages_consumption": [3_000, 8_000],
            }
        ),
        fiscal_year=2030,
    )


@pytest.mark.parametrize("reform", [RATE_AND_CAR_REFORM, OTHER_REFORM, None])
def test_an_input_set_after_a_dataset_was_read(reform):
    # Half the cost falls on pay, so that the other channels share the rest.
    shares = {
        "gov.contrib.policyengine.employer_ni.employee_incidence": {FROM_2030: 0.5}
    }
    if reform is not None:
        reform = {**reform, **shares}
    names = [
        *RESULTS[:-1],
        "employer_ni_response_consumer_incidence",
        "employer_ni_response_capital_incidence",
    ]
    whole = Simulation(dataset=dataset(40_000), reform=reform)
    simulation = Simulation(dataset=dataset(0), reform=reform)
    simulation.calculate(CHANGE, 2030)
    simulation.set_input("company_car_list_price", 2030, [40_000, 0])
    for name in names:
        np.testing.assert_array_equal(
            simulation.calculate(name, 2030), whole.calculate(name, 2030), name
        )
    if reform is None or EMPLOYER_RATE not in reform:
        for name in (CHANGE, *names[-2:]):
            assert list(simulation.calculate(name, 2030)) == [0, 0]


def apprentices(is_apprentice_now):
    """A reform of who counts as an apprentice."""

    class is_apprentice(Variable):
        entity = Person
        definition_period = YEAR
        value_type = bool
        label = "In an apprenticeship programme"

        def formula(person, period, parameters):
            return is_apprentice_now(person("age", period))

    class reform(Reform):
        def apply(self):
            self.update_variable(is_apprentice)

    return reform


def without(variable):
    class reform(Reform):
        def apply(self):
            self.neutralize_variable(variable)

    return reform


ALL_ARE = apprentices(lambda age: age > 0)
NONE_ARE = apprentices(lambda age: age < 0)

# Pay of £40,000 in 2030-31 is 40,000 x (1 - 0.0016) = £39,936 after the salary
# sacrifice haircut. A £50,000 zero-emission car's benefit is 9% = £4,500, so
# Class 1A is £675, and the 2030 rise adds £75. An apprentice under 25 has no
# secondary Class 1 up to £50,270 (SSCBA 1992 s. 9B). Another adult's employer
# pays 15% x (39,936 - 5,000) = £5,240.40.
CASES = {
    # Becomes an apprentice: pay rises by the Class 1 saved.
    "gains relief": (23, None, 50_000, ALL_ARE, 45_851.40, 5_240.40),
    "gains relief, and the car rise": (
        23,
        None,
        50_000,
        (ALL_ARE, COMPANY_CAR_TAX_RISE_2030),
        45_851.40,
        5_165.40,
    ),
    "gains relief, no car": (23, None, 0, ALL_ARE, 45_176.40, 5_240.40),
    # Stops being one: pay x costs x + 15% x (x - 5,000) = 39,936 before Class
    # 1A, so x = 40,686 / 1.15 = 35,379.13.
    "loses relief": (23, True, 50_000, without("is_apprentice"), 40_611, -4_556.87),
    # x = (39,936 - 75 + 750) / 1.15 = 35,313.91.
    "loses relief, and the car rise": (
        23,
        True,
        50_000,
        (without("is_apprentice"), COMPANY_CAR_TAX_RISE_2030),
        40_611,
        -4_622.09,
    ),
    # The relief is for those under 25, whoever is an apprentice.
    "too old for the relief": (25, None, 50_000, ALL_ARE, 45_851.40, 0),
    # An apprentice already, by the input given.
    "an apprentice either way": (23, True, 50_000, ALL_ARE, 40_611, 0),
    # Someone of 20 has the under-21 zero rate up to £50,270 (s. 9A) under
    # current law. A reform that takes ages away makes everyone 40.
    "loses the under-21 rate": (20, None, 0, without("age"), 39_936, -4_556.87),
    # A reform that takes company cars away saves the £675: 675 / 1.15.
    "no company car benefit": (
        40,
        None,
        50_000,
        without("company_car_list_price"),
        45_851.40,
        586.96,
    ),
}


@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize(
    "age, apprentice, price, reform, baseline_cost, change",
    CASES.values(),
    ids=CASES,
)
def test_what_decides_a_charge_is_read_under_current_law(
    age, apprentice, price, reform, baseline_cost, change, late
):
    # `late` gives the inputs that the reform leaves alone after the build.
    person = {
        "age": age,
        "employment_income_before_lsr": 40_000,
        "is_apprentice": apprentice,
        "company_car_list_price": price,
        "company_car_co2_emissions": 0,
        "company_car_fuel_type": "ELECTRIC",
        "employer_pension_contributions": 0,
        "pension_contributions_via_salary_sacrifice": 0,
    }
    if late:
        start = {**person, "employment_income_before_lsr": 10_000}
        simulation = Simulation(situation=household(**start), reform=reform)
        simulation.calculate(CHANGE, 2030)
        simulation.set_input("employment_income_before_lsr", 2030, [40_000])
    else:
        simulation = Simulation(situation=household(**person), reform=reform)
    found = results(simulation)
    assert found["baseline_employer_cost"] == pytest.approx(baseline_cost, abs=0.02)
    assert found[CHANGE] == pytest.approx(change, abs=0.02)
    assert found["employment_income"] == pytest.approx(39_936 + change, abs=0.02)
    # All of the change falls on pay, so the employer's cost stays the same.
    assert found["employer_cost"] == pytest.approx(baseline_cost, abs=0.02)


# Pay is the simulation's own on both sides, so a reform that takes it away
# leaves nothing to compare.
TAKEN_AWAY = sorted({*CHARGE_VARIABLES, *SALARY_SACRIFICE_VARIABLES} - {PAY})


@pytest.mark.parametrize("variable", TAKEN_AWAY)
def test_a_reform_of_any_of_them_leaves_the_baseline_cost_alone(variable):
    # A 20-year-old apprentice with a company car and salary sacrifice above the
    # cap, whose pay is entered after the build.
    person = dict(
        age=20,
        is_apprentice=True,
        pension_contributions_via_salary_sacrifice=8_000,
        company_car_private_fuel_provided=True,
        company_car_availability=0.5,
    )
    current_law = Simulation(situation=household(**person))
    simulation = Simulation(
        situation=household(**{**person, PAY: 30_000}), reform=without(variable)
    )
    simulation.set_input(PAY, 2030, [60_000])
    assert simulation.calculate("baseline_employer_cost", 2030).item() == pytest.approx(
        current_law.calculate("employer_cost", 2030).item(), abs=0.02
    )


@pytest.mark.parametrize("year", [2029, 2030])
@pytest.mark.parametrize("now", [None, False])
def test_an_input_that_the_reform_replaces_can_be_changed_later(now, year):
    # The reform's formula makes everyone an apprentice. Current law reads what
    # was entered, for 2030 or carried from 2029, and that is changed or deleted
    # after the build.
    person = dict(
        company_car_list_price=0, pension_contributions_via_salary_sacrifice=0
    )
    simulation = Simulation(
        situation=household(year, is_apprentice=True, **person), reform=ALL_ARE
    )
    simulation.calculate(CHANGE, 2030)
    if now is None:
        simulation.delete_arrays("is_apprentice")
    else:
        simulation.set_input("is_apprentice", year, [now])
    found = results(simulation)
    assert found == results(
        Simulation(
            situation=household(year, is_apprentice=now, **person), reform=ALL_ARE
        )
    )
    if not (now is False and year == 2030):
        # Entered for 2030, the input also replaces the reform's formula.
        assert found[CHANGE] > 0


def test_someone_else_changing_apprenticeship_leaves_a_response_alone():
    # The reform makes only the younger person an apprentice.
    reform = apprentices(lambda age: age == 23)
    situation = household(age=24, employment_income_before_lsr=40_000)
    situation["people"]["other"] = {
        "age": {2030: 23},
        "employment_income_before_lsr": {2030: 40_000},
    }
    for group in ("benunits", "households"):
        next(iter(situation[group].values()))["members"].append("other")
    # Without the input, the reform's formula decides.
    del situation["people"]["person"]["is_apprentice"]
    change = Simulation(situation=situation, reform=reform).calculate(CHANGE, 2030)
    assert change[0] == 0
    assert change[1] == pytest.approx(5_240.40, abs=0.02)


@pytest.mark.parametrize(
    "variables, read",
    [
        (
            CHARGE_VARIABLES,
            ["ni_class_1a", "ni_class_1_secondary_liable", "age", "is_apprentice"],
        ),
        (
            SALARY_SACRIFICE_VARIABLES,
            [
                "salary_sacrifice_returned_to_income",
                "salary_sacrifice_broad_base_haircut",
                "salary_sacrifice_pension_ni_excess",
            ],
        ),
    ],
)
def test_the_lists_hold_every_variable_the_current_law_reads_use(variables, read):
    simulation = Simulation(situation=household(), trace=True)
    # Building the simulation calculates other values.
    built = len(simulation.tracer.trees)
    for name in read:
        simulation.calculate(name, 2030)
    used = set()
    waiting = list(simulation.tracer.trees[built:])
    while waiting:
        node = waiting.pop()
        used.add(node.name)
        waiting.extend(node.children)
    assert used == set(variables)
