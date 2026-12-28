"""Throwaway: can a simulation read its reform's own variable once it has taken
another's people? Made-up people only. Not for merging."""

import pytest
from policyengine_core.errors import VariableNotFoundError
from policyengine_core.periods import YEAR
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk import Simulation
from policyengine_uk.entities import Person

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


class made_up_amount(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Made-up amount"


class made_up_double(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Twice the made-up amount"

    def formula(person, period, parameters):
        return 2 * person("made_up_amount", period)


class AddVariables(Reform):
    def apply(self):
        self.add_variable(made_up_amount)
        self.add_variable(made_up_double)


def one(age, reform=None):
    return Simulation(situation={"age": {2025: age}}, reform=reform)


def test_without_other_people_it_reads_them():
    simulation = one(40, AddVariables)
    simulation.set_input("made_up_amount", 2025, [123])
    assert simulation.calculate("made_up_double", 2025)[0] == 246


def test_from_a_donor_with_the_same_reform_it_reads_them():
    simulation = one(40, AddVariables)
    simulation.build_from_populations(one(50, AddVariables).populations)
    simulation.set_input("made_up_amount", 2025, [123])
    assert simulation.calculate("made_up_double", 2025)[0] == 246


def test_from_a_donor_without_the_reform_it_reads_them():
    simulation = one(40, AddVariables)
    simulation.build_from_populations(one(50).populations)
    assert "made_up_amount" in simulation.tax_benefit_system.variables
    simulation.set_input("made_up_amount", 2025, [123])
    assert simulation.calculate("made_up_double", 2025)[0] == 246


def test_the_cause_is_the_system_that_the_entities_name():
    simulation, donor = one(40, AddVariables), one(50)
    own = {key: each.entity for key, each in simulation.populations.items()}
    assert own["person"]._tax_benefit_system is simulation.tax_benefit_system
    simulation.build_from_populations(donor.populations)
    taken = simulation.populations["person"].entity
    assert taken._tax_benefit_system is donor.tax_benefit_system
    for name in ("made_up_amount", "made_up_double"):
        with pytest.raises(VariableNotFoundError):
            simulation.calculate(name, 2025)
    with pytest.raises(VariableNotFoundError):
        simulation.set_input("made_up_amount", 2025, [123])
    for key, population in simulation.populations.items():
        population.entity = own[key]
    simulation.set_input("made_up_amount", 2025, [123])
    assert simulation.calculate("made_up_double", 2025)[0] == 246
    assert "made_up_amount" not in donor.tax_benefit_system.variables


SPLIT_INCOME = {
    "gov.contrib.cps.marriage_tax_reforms.marriage_neutral_it.neutralise_income_tax": {
        "2025": True
    }
}


def couple(reform=None):
    """A married couple in 2025-26: one has pay of £60,000, the other none."""
    return Simulation(
        situation={
            "people": {
                "earner": {"age": {2025: 40}, "employment_income": {2025: 60_000}},
                "spouse": {"age": {2025: 40}},
            },
            "benunits": {
                "couple": {
                    "members": ["earner", "spouse"],
                    "is_married": {2025: True},
                }
            },
            "households": {"home": {"members": ["earner", "spouse"]}},
        },
        reform=reform,
    )


def test_a_reform_of_the_package_works_on_people_taken_from_current_law():
    direct = couple(SPLIT_INCOME).calculate("income_tax", 2025).sum()
    assert direct < couple().calculate("income_tax", 2025).sum()
    simulation = couple(SPLIT_INCOME)
    simulation.build_from_populations(couple().populations)
    assert simulation.calculate("income_tax", 2025).sum() == pytest.approx(direct)
