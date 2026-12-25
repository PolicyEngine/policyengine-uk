"""The employer NI comparison is of two sets of rules for one household.

Its current-law side must hold the simulation's own inputs, whenever and however
they were given, and must read everything that decides a person's charge under
current law. So an input given after the simulation was built makes no
difference from current law, and a reform of who is an apprentice does.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.parameters import Parameter, ParameterNode

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.model_api import YEAR, Person, Reform, Scenario, Variable
from policyengine_uk.scenarios.company_car_tax_rise_2030 import (
    COMPANY_CAR_TAX_RISE_2030,
)
from policyengine_uk.utils.employer_ni import (
    CHARGE_VARIABLES,
    CLASS_1_VARIABLES,
    SALARY_SACRIFICE_VARIABLES,
    is_redefined,
)

FIXED_COST_VARIABLES = (
    "statutory_sick_pay",
    "statutory_maternity_pay",
    "statutory_paternity_pay",
    "employer_pension_contributions",
)
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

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


# Someone of 40 on £40,000, with a £50,000 zero-emission car unless a test says
# otherwise: current law's cost is £45,851.40 (see CASES).
WORKER = {
    "age": 40,
    "employment_income_before_lsr": 40_000,
    "is_apprentice": None,
    "company_car_list_price": 50_000,
    "company_car_co2_emissions": 0,
    "company_car_fuel_type": "ELECTRIC",
    "employer_pension_contributions": 0,
    "pension_contributions_via_salary_sacrifice": 0,
}
CAR = "company_car_list_price"


def abolishing(variable):
    """A reform that takes a variable away with Core's gov.abolitions."""

    class reform(Reform):
        def apply(self):
            gov = self.parameters.gov
            if "abolitions" not in gov.children:
                gov.add_child("abolitions", ParameterNode("gov.abolitions", data={}))
            gov.abolitions.add_child(
                variable,
                Parameter(
                    f"gov.abolitions.{variable}",
                    data={"values": {"2015-01-01": False, "2030-01-01": True}},
                ),
            )

    return reform


def defining(name, function, kind=float):
    """A reform that gives a person's variable the formula `function(person,
    period)`."""

    def formula(person, period, parameters):
        return function(person, period)

    attributes = dict(
        entity=Person,
        definition_period=YEAR,
        value_type=kind,
        label=name,
        formula=formula,
    )

    class reform(Reform):
        def apply(self):
            self.update_variable(type(name, (Variable,), attributes))

    return reform


@pytest.mark.parametrize("reform", [without(CAR), abolishing(CAR)])
@pytest.mark.parametrize("calculate_first", [False, True])
@pytest.mark.parametrize("start", [None, 0, 20_000])
def test_an_input_stored_before_a_reform_takes_it_away(start, calculate_first, reform):
    # The employer saves the £675 on the car as it was just before the reform.
    simulation = Simulation(situation=household(**{**WORKER, CAR: start}))
    if calculate_first:
        results(simulation)
    simulation.set_input(CAR, 2030, [50_000])
    assert simulation.calculate("ni_class_1a", 2030).item() == pytest.approx(675)
    simulation.apply_reform(reform)
    found = results(simulation)
    assert found == results(Simulation(situation=household(**WORKER), reform=reform))
    assert found["baseline_employer_cost"] == pytest.approx(45_851.40, abs=0.02)
    assert found[CHANGE] == pytest.approx(675 / 1.15, abs=0.02)
    assert found["employment_income"] == pytest.approx(40_522.96, abs=0.02)


@pytest.mark.parametrize("reform", [without(CAR), abolishing(CAR)])
def test_a_car_entered_under_the_2030_rise_before_a_reform_takes_it_away(reform):
    # The rise costs the employer £75 while there is a car. When the car goes,
    # the employer saves current law's £675.
    simulation = Simulation(
        situation=household(**{**WORKER, CAR: 0}), reform=COMPANY_CAR_TAX_RISE_2030
    )
    simulation.set_input(CAR, 2030, [50_000])
    assert results(simulation)[CHANGE] == pytest.approx(-75 / 1.15, abs=0.02)
    simulation.apply_reform(reform)
    found = results(simulation)
    assert found[CHANGE] == pytest.approx(675 / 1.15, abs=0.02)
    assert found["employer_cost"] == pytest.approx(45_851.40, abs=0.02)


@pytest.mark.parametrize("reform", [without(CAR), abolishing(CAR)])
def test_an_input_deleted_before_a_reform_takes_it_away(reform):
    simulation = Simulation(situation=household(**WORKER))
    simulation.delete_arrays(CAR)
    simulation.apply_reform(reform)
    assert results(simulation)[CHANGE] == 0


def test_an_input_set_after_a_reform_abolishes_it_is_stored():
    # An abolished variable still stores inputs. A neutralized one does not, so
    # current law keeps the last value entered before the reform.
    simulation = Simulation(
        situation=household(**{**WORKER, CAR: 0}), reform=abolishing(CAR)
    )
    simulation.set_input(CAR, 2030, [50_000])
    assert results(simulation)[CHANGE] == pytest.approx(675 / 1.15, abs=0.02)

    simulation = Simulation(situation=household(**WORKER), reform=without(CAR))
    with pytest.warns(Warning, match="neutralized"):
        simulation.set_input(CAR, 2030, [20_000])
    assert results(simulation)[CHANGE] == pytest.approx(675 / 1.15, abs=0.02)


def test_every_kind_of_input_survives_the_reform_that_takes_it_away():
    # Current law reads what was entered last before the reform: an age, an
    # Enum and a yes or no, and one carried from the year before.
    person = {**WORKER, "age": 23, "company_car_fuel_type": "PETROL"}
    late = {"company_car_co2_emissions": 120, "is_apprentice": True}
    names = ("age", "company_car_fuel_type", *late)
    whole = Simulation(situation=household(**person, year=2029))
    simulation = Simulation(situation=household(**{**person, "age": 40}, year=2029))
    results(simulation)
    simulation.set_input("age", 2029, [23])
    for each in (whole, simulation):
        for name, value in late.items():
            each.set_input(name, 2029, [value])
    cost = results(whole)["employer_cost"]
    for name in names:
        simulation.apply_reform(without(name))
        assert results(simulation)["baseline_employer_cost"] == pytest.approx(
            cost, abs=0.02
        )


@pytest.mark.parametrize("early", [False, True])
def test_a_scenario_that_takes_an_input_away_at_either_time(early):
    # Before the household is read, Core ignores the input, and the baseline's
    # stands.
    scenario = Scenario(
        simulation_modifier=lambda simulation: (
            simulation.tax_benefit_system.neutralize_variable(CAR)
        ),
        applied_before_data_load=early,
    )
    simulation = Simulation(situation=household(**WORKER), scenario=scenario)
    assert results(simulation)[CHANGE] == pytest.approx(675 / 1.15, abs=0.02)


# Reforms that remove a charge, or define it anew: the change in pay, and the
# charge afterwards. Pay is £39,936, Class 1 £5,240.40 and Class 1A £675, or
# £750 after the 2030 car rise.
CHARGES = {
    "Class 1": (without("ni_class_1_employer"), 5_240.40, 675),
    "Class 1, abolished": (abolishing("ni_class_1_employer"), 5_240.40, 675),
    "Class 1, by a formula of nil": (
        defining(
            "ni_class_1_employer", lambda person, period: person("age", period) * 0
        ),
        5_240.40,
        675,
    ),
    "Class 1, and the car rise": (
        (without("ni_class_1_employer"), COMPANY_CAR_TAX_RISE_2030),
        5_165.40,
        750,
    ),
    "Class 1, by a formula of nil, and the car rise": (
        (
            defining(
                "ni_class_1_employer", lambda person, period: person("age", period) * 0
            ),
            COMPANY_CAR_TAX_RISE_2030,
        ),
        5_165.40,
        750,
    ),
    # The higher rate still applies to Class 1A.
    "Class 1, and a rate rise": (
        (without("ni_class_1_employer"), {EMPLOYER_RATE: {FROM_2030: 0.16}}),
        5_195.40,
        720,
    ),
    # Without earnings for Class 1, 15% x (0 - 5,000) is nothing.
    "Class 1's earnings": (without("ni_class_1_income"), 5_240.40, 675),
    "Class 1's earnings, and the car rise": (
        (without("ni_class_1_income"), COMPANY_CAR_TAX_RISE_2030),
        5_165.40,
        750,
    ),
    "Class 1A": (without("ni_class_1a"), 586.96, 5_328.44),
    "the car benefit": (without("company_car_benefit"), 586.96, 5_328.44),
    "benefits in kind, and the car rise": (
        (without("benefits_in_kind"), COMPANY_CAR_TAX_RISE_2030),
        586.96,
        5_328.44,
    ),
    "both": (
        (without("ni_class_1_employer"), without("ni_class_1a")),
        5_915.40,
        0,
    ),
    "their total": (without("ni_employer"), 5_915.40, 0),
    "their total, and the car rise": (
        (without("ni_employer"), COMPANY_CAR_TAX_RISE_2030),
        5_915.40,
        0,
    ),
    "a charge of £1,000 instead of Class 1": (
        defining(
            "ni_class_1_employer",
            lambda person, period: person("age", period) * 0 + 1_000,
        ),
        4_240.40,
        1_675,
    ),
}


@pytest.mark.parametrize("charge", ["ni_class_1_employer", "ni_employer"])
def test_a_charge_that_the_baseline_lacks_too_is_not_removed(charge):
    # The reform is compared with a baseline that has the same removal.
    simulation = Simulation(situation=household(**WORKER), reform=without(charge))
    simulation.baseline = Simulation(
        situation=household(**WORKER), reform=without(charge)
    )
    assert results(simulation)[CHANGE] == 0


@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize("reform, change, charge", CHARGES.values(), ids=CHARGES)
def test_a_reform_that_removes_or_replaces_a_charge(reform, change, charge, late):
    if late:
        # The car and the pay are entered after the build. The structural part
        # of the reform comes last.
        parts = reform if isinstance(reform, tuple) else (reform,)
        parameters = [part for part in parts if isinstance(part, dict)]
        start = {**WORKER, CAR: 0, PAY: 10_000}
        simulation = Simulation(
            situation=household(**start), reform=parameters[0] if parameters else None
        )
        results(simulation)
        simulation.set_input(CAR, 2030, [50_000])
        simulation.set_input(PAY, 2030, [40_000])
        for part in parts:
            if not isinstance(part, dict):
                simulation.apply_reform(part)
    else:
        simulation = Simulation(situation=household(**WORKER), reform=reform)
    found = results(simulation)
    assert found[CHANGE] == pytest.approx(change, abs=0.02)
    assert found["ni_employer"] == pytest.approx(charge, abs=0.02)
    for cost in ("baseline_employer_cost", "adjusted_employer_cost", "employer_cost"):
        assert found[cost] == pytest.approx(45_851.40, abs=0.03), cost


@pytest.mark.parametrize("pay", [0, 4_000, 5_000, 5_008.01, 5_009])
def test_pay_at_the_threshold_when_class_1_and_the_car_go(pay):
    # Pay is 0.16% less than entered, and the threshold is £5,000. The employer
    # saves all of the £675 and any Class 1, whichever side pay is on.
    simulation = Simulation(
        situation=household(**{**WORKER, PAY: pay}),
        reform=(without("ni_class_1_employer"), without(CAR)),
    )
    before = pay * 0.9984
    saved = 675 + 0.15 * max(before - 5_000, 0) if pay else 0
    assert results(simulation)[CHANGE] == pytest.approx(saved, abs=0.02)


def test_someone_a_new_definition_leaves_alone_has_no_response():
    # Class 1 stops for people of 50 and over. The other person's rule stays.
    def formula(person, period):
        pay = person("ni_class_1_income", period)
        return (person("age", period) < 50) * 0.15 * np.maximum(pay - 5_000, 0)

    situation = household(**{**WORKER, PAY: 38_123.45})
    situation["people"]["other"] = {"age": {2030: 55}, PAY: {2030: 40_000}}
    for group in ("benunits", "households"):
        next(iter(situation[group].values()))["members"].append("other")
    change = Simulation(
        situation=situation, reform=defining("ni_class_1_employer", formula)
    ).calculate(CHANGE, 2030)
    assert change[0] == 0
    assert change[1] == pytest.approx(5_240.40, abs=0.02)


@pytest.mark.parametrize(
    "extra, change",
    # The weighted costs: two people save £5,240.40 and three save
    # 15% x (79,872 - 5,000) = £11,230.80 and four 15% x (59,904 - 5,000) =
    # £8,235.60. The rise costs the first five £75 each.
    [((), -77_115.60), ((COMPANY_CAR_TAX_RISE_2030,), -76_740.60)],
)
def test_the_other_channels_share_what_the_removal_saves(extra, change):
    data = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3],
                "person_benunit_id": [1, 2, 3],
                "person_household_id": [1, 2, 3],
                "age": [40, 45, 50],
                "employment_income": [40_000, 80_000, 60_000],
                "company_car_list_price": [50_000, 50_000, 0],
                "company_car_co2_emissions": [0, 0, 0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2, 3]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2, 3],
                "household_weight": [2, 3, 4],
                "region": ["LONDON", "WALES", "LONDON"],
                "council_tax": [0, 0, 0],
                "tenure_type": ["OWNED_OUTRIGHT"] * 3,
                "rent": [0, 0, 0],
                "corporate_wealth": [10_000, 60_000, 30_000],
                "food_and_non_alcoholic_beverages_consumption": [3_000, 8_000, 5_000],
            }
        ),
        fiscal_year=2030,
    )
    on_employers = {
        "gov.contrib.policyengine.employer_ni.employee_incidence": {FROM_2030: 0}
    }
    simulation = Simulation(
        dataset=data, reform=(without("ni_class_1_employer"), *extra, on_employers)
    )
    weight = np.array([2, 3, 4])

    def total(world, name):
        return (np.asarray(world.calculate(name, 2030), dtype=float) * weight).sum()

    assert total(simulation, "adjusted_employer_cost") - total(
        simulation, "baseline_employer_cost"
    ) == pytest.approx(change, abs=0.2)
    assert total(simulation, "employer_cost") - total(
        simulation.baseline, "employer_cost"
    ) == pytest.approx(change, abs=0.2)
    for channel in ("consumer", "capital"):
        assert total(
            simulation, f"employer_ni_response_{channel}_incidence"
        ) == pytest.approx(change / 2, abs=0.2)


TENTH_OF_PAY = defining(
    "benefits_in_kind", lambda person, period: person("employment_income", period) * 0.1
)


@pytest.mark.parametrize("first", [CHANGE, "employment_income", "benefits_in_kind"])
@pytest.mark.parametrize(
    "year, reform, pay, change",
    [
        # Class 1A is taken at pay before the response, £600: pay is
        # (40,000 + 5,250 - 600 + 750) / 1.15 = 39,478.26.
        (2026, TENTH_OF_PAY, 40_000, -521.74),
        # 15% x 3,993.60 = 599.04, off a cost of 39,936 + 5,240.40.
        (2030, TENTH_OF_PAY, 39_936, -520.90),
        # The car's £750 a year goes too: the rise adds nothing.
        (2030, (TENTH_OF_PAY, COMPANY_CAR_TAX_RISE_2030), 39_936, -520.90),
    ],
)
def test_a_benefit_that_depends_on_pay_is_taken_before_the_response(
    year, reform, pay, change, first
):
    person = {**WORKER, CAR: 0}
    for late in (False, True):
        start = {**person, PAY: 10_000} if late else person
        simulation = Simulation(situation=household(year, **start), reform=reform)
        if late:
            simulation.calculate(first, year)
            simulation.set_input(PAY, year, [40_000])
        simulation.calculate(first, year)
        found = results(simulation, year)
        assert found[CHANGE] == pytest.approx(change, abs=0.02)
        assert found["employment_income"] == pytest.approx(pay + change, abs=0.02)
        # The benefit itself follows pay after the response.
        assert simulation.calculate("benefits_in_kind", year).item() == pytest.approx(
            (pay + change) / 10, abs=0.02
        )


def test_an_apprenticeship_that_depends_on_pay_is_taken_before_the_response():
    # A 23-year-old counts as an apprentice while pay is under £40,000. It is
    # £39,936 before the response, so there is no Class 1.
    reform = defining(
        "is_apprentice",
        lambda person, period: person("employment_income", period) < 40_000,
        bool,
    )
    person = {**WORKER, "age": 23, CAR: 0}
    simulation = Simulation(situation=household(**person), reform=reform)
    assert results(simulation)[CHANGE] == pytest.approx(5_240.40, abs=0.02)


def share_of_pay(name, share):
    return defining(
        name, lambda person, period: person("employment_income", period) * share
    )


PENSION_FROM_PAY = share_of_pay("employer_pension_contributions", 0.03)


@pytest.mark.parametrize(
    "reform, change, cost",
    [
        # The rise costs £75, so pay falls by 75 / 1.15. The pension follows
        # pay: 39,870.78 + 1,196.12 + 15% x (39,870.78 - 5,000) + 750.
        ((PENSION_FROM_PAY, COMPANY_CAR_TAX_RISE_2030), -65.22, 47_047.52),
        # Statutory pay is charged Class 1 too:
        # 39,870.78 + 3,987.08 + 15% x (43,857.86 - 5,000) + 750.
        *(
            (
                (share_of_pay(name, 0.1), COMPANY_CAR_TAX_RISE_2030),
                -65.22,
                50_436.54,
            )
            for name in FIXED_COST_VARIABLES
            if name.startswith("statutory")
        ),
        # The employer saves £675 of Class 1A: 675 / 1.15.
        ((PENSION_FROM_PAY, without(CAR)), 586.96, 47_067.09),
        # The employer saves 15% x (39,936 - 5,000).
        ((PENSION_FROM_PAY, without("ni_class_1_employer")), 5_240.40, 47_206.69),
        # The rate also raises Class 1A, by £45:
        # (39,936 + 5,240.40 - 45 + 800) / 1.16 - 39,936.
        ((PENSION_FROM_PAY, {EMPLOYER_RATE: {FROM_2030: 0.16}}), -339.96, 47_039.28),
        # No charge changes, so pay stands: 39,936 + 1,198.08 + 5,240.40 + 675.
        (PENSION_FROM_PAY, 0, 47_049.48),
    ],
)
def test_a_pension_or_statutory_pay_that_depends_on_pay(reform, change, cost):
    # No pension is entered: an input would stand in for the reform's formula.
    person = {**WORKER, "employer_pension_contributions": None}
    for first in (CHANGE, "employment_income", "employer_cost"):
        simulation = Simulation(situation=household(**person), reform=reform)
        simulation.calculate(first, 2030)
        found = results(simulation)
        assert found[CHANGE] == pytest.approx(change, abs=0.02)
        assert found["employment_income"] == pytest.approx(39_936 + change, abs=0.02)
        assert found["employer_cost"] == pytest.approx(cost, abs=0.03)


@pytest.mark.parametrize(
    "person, change",
    [
        # Pay is £4,792.32, and £4,936.09 with statutory pay: no Class 1, so
        # pay falls by the whole £75.
        ({PAY: 4_800}, -75),
        # Pay is £4,892.16, and £5,038.92 with statutory pay. The cost before
        # is 5,038.92 + 5.84 + 675. Less £750, it is £4,969.76, which bears no
        # Class 1, so pay falls by 5,038.92 - 4,969.76.
        ({PAY: 4_900}, -69.16),
        # No Class 1 at 20, up to £50,270. At 21 it is due from £5,000.
        ({"age": 20}, -75),
        ({"age": 21}, -65.22),
    ],
)
def test_statutory_pay_that_depends_on_pay_either_side_of_a_limit(person, change):
    simulation = Simulation(
        situation=household(**{**WORKER, **person}),
        reform=(
            share_of_pay("statutory_maternity_pay", 0.03),
            COMPANY_CAR_TAX_RISE_2030,
        ),
    )
    assert results(simulation)[CHANGE] == pytest.approx(change, abs=0.02)


@pytest.mark.parametrize(
    "then, changes, costs",
    [
        # Two people instead of one have no current-law copy, so pay stands.
        # Costs are 39,936 + 5,240.40 + 599.04 and 29,952 + 3,742.80 + 449.28.
        ([40_000, 30_000], [0, 0], [45_775.44, 34_144.08]),
        # One person still has one. The new pay is an input, and the benefit is
        # the reform's: 15% x 2,995.20 / 1.15. The cost after that is
        # 29,561.32 + 15% x (29,561.32 - 5,000) + 15% x 2,956.13.
        ([30_000], [-390.68], [33_688.94]),
    ],
)
def test_a_benefit_that_depends_on_pay_in_a_rebuilt_simulation(then, changes, costs):
    def people(*pay):
        situation = several(len(pay), **{**WORKER, CAR: 0})
        for person, amount in zip(situation["people"].values(), pay):
            person[PAY] = {2030: amount}
        return situation

    simulation = Simulation(situation=people(40_000), reform=TENTH_OF_PAY)
    simulation.build_from_situation(people(*then))
    np.testing.assert_allclose(simulation.calculate(CHANGE, 2030), changes, atol=0.02)
    np.testing.assert_allclose(
        simulation.calculate("employment_income", 2030),
        np.array(then) * 0.9984 + changes,
        atol=0.02,
    )
    np.testing.assert_allclose(
        simulation.calculate("adjusted_employer_cost", 2030), costs, atol=0.03
    )


@pytest.mark.parametrize("first", [CHANGE, "employment_income", "benefits_in_kind"])
@pytest.mark.parametrize(
    "last_year, benefit, change",
    [
        # £29,952 of pay, a benefit of £2,995.20 and Class 1A of £449.28.
        (30_000, 2_995.20, -390.68),
        (None, 0, 0),
    ],
)
def test_a_benefit_worth_a_tenth_of_last_years_pay(last_year, benefit, change, first):
    situation = household(**{**WORKER, CAR: 0})
    if last_year is not None:
        situation["people"]["person"][PAY][2029] = last_year
    simulation = Simulation(
        situation=situation,
        reform=defining(
            "benefits_in_kind",
            lambda person, period: person("employment_income", period.last_year) * 0.1,
        ),
    )
    simulation.calculate(first, 2030)
    found = results(simulation)
    assert found[CHANGE] == pytest.approx(change, abs=0.02)
    assert found["employment_income"] == pytest.approx(39_936 + change, abs=0.02)
    assert simulation.calculate("benefits_in_kind", 2030).item() == pytest.approx(
        benefit, abs=0.02
    )
    # The benefit doesn't follow this year's pay, so the cost holds exactly.
    assert found["employer_cost"] == pytest.approx(45_176.40, abs=0.02)


@pytest.mark.parametrize(
    "reform",
    [None, RATE_AND_CAR_REFORM, OTHER_REFORM],
)
def test_parameters_alone_define_nothing_anew(reform):
    # So these simulations read the charges as they stand, with no branch.
    simulation = Simulation(situation=household(), reform=reform)
    results(simulation)
    names = (
        *CHARGE_VARIABLES,
        *CLASS_1_VARIABLES,
        *FIXED_COST_VARIABLES,
        *SALARY_SACRIFICE_VARIABLES,
    )
    for year in (2015, 2025, 2030):
        assert not is_redefined(simulation, names, year)
    assert not any("before_employer_ni" in name for name in simulation.branches)
