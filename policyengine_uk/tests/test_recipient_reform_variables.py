"""Population transfers between independently reformed simulations (#3874)."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import Household, Reform, Variable, periods
from policyengine_uk.tests.test_cps_marriage_tax_reforms import changes, couple

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
YEAR = 2026
NEUTRAL = changes({"marriage_neutral_it.neutralise_income_tax": True})


class recipient_amount(Variable):
    label = "Test amount added by the recipient"
    value_type = float
    entity = Household
    definition_period = periods.YEAR


class AddAmount(Reform):
    def apply(self):
        self.add_variable(recipient_amount)


def test_recipient_input():
    donor = Simulation(situation=couple(YEAR, 70_000, child_age=None))
    recipient = Simulation(situation=couple(YEAR, 0), reform=AddAmount)
    recipient.build_from_populations(donor.populations)
    recipient.set_input("recipient_amount", YEAR, [123])
    assert recipient.calculate("recipient_amount", YEAR).tolist() == [123]
    assert "recipient_amount" not in donor.tax_benefit_system.variables


@pytest.mark.parametrize("recipient_first", [True, False])
@pytest.mark.parametrize(
    "pay, split, ordinary",
    [
        # Split: 2 x (pay / 2 - 12,570) x 20%. No Child Benefit charge.
        # Ordinary: 37,700 x 20% + (pay - 50,270) x 40%.
        (70_000, 8_972.0000, 15_432.0000),
        (69_246, 8_821.2000, 15_130.4000),
    ],
)
def test_income_tax_after_transfer(pay, split, ordinary, recipient_first):
    donor = Simulation(situation=couple(YEAR, pay, child_age=None))
    recipient = Simulation(situation=couple(YEAR, 0), reform=NEUTRAL)
    recipient.build_from_populations(donor.populations)
    cases = [(recipient, split), (donor, ordinary)]
    for sim, expected in cases if recipient_first else reversed(cases):
        assert sim.calculate("income_tax", YEAR).sum() == pytest.approx(
            expected, abs=0.01
        )


def test_redefined_input_uses_recipient_definition():
    class IgnorePay(Reform):
        def apply(self):
            self.neutralize_variable("employment_income")

    donor = Simulation(situation=couple(YEAR, 70_000, child_age=None))
    recipient = Simulation(situation=couple(YEAR, 0), reform=IgnorePay)
    recipient.build_from_populations(donor.populations)
    assert recipient.get_holder("employment_income").variable.is_neutralized
    assert not donor.get_holder("employment_income").variable.is_neutralized
    assert recipient.calculate("employment_income", YEAR).tolist() == [0, 0]
    assert donor.calculate("employment_income", YEAR).tolist() == [70_000, 0]


def test_successive_transfers_keep_groups_and_separate_inputs():
    situation = {
        "people": {p: {"age": {YEAR: 40}} for p in "abcd"},
        "benunits": {
            "one": {"members": ["a", "b"]},
            "two": {"members": ["c"]},
            "three": {"members": ["d"]},
        },
        "households": {
            "first": {"members": ["a", "b", "d"]},
            "second": {"members": ["c"]},
        },
    }
    donor = Simulation(situation=situation, reform=AddAmount)
    donor.set_input("recipient_amount", YEAR, [123, 456])
    copy = Simulation(situation=couple(YEAR, 0), reform=AddAmount)
    copy.build_from_populations(donor.populations)
    assert copy.persons.household("recipient_amount", YEAR).tolist() == [
        123,
        123,
        456,
        123,
    ]
    copy.set_input("recipient_amount", YEAR, [7, 8])
    plain = Simulation(situation=couple(YEAR, 0))
    plain.build_from_populations(copy.populations)
    assert "recipient_amount" not in plain.to_input_dict()
    assert copy.calculate("recipient_amount", YEAR).tolist() == [7, 8]
    assert donor.calculate("recipient_amount", YEAR).tolist() == [123, 456]
    for sim in (plain, copy, donor):
        system = sim.tax_benefit_system
        for entity in (system.person_entity, *system.group_entities):
            assert sim.populations[entity.key].entity is entity
        assert sim.benunit.members is sim.persons
        assert sim.household.members is sim.persons
        assert sim.benunit.nb_persons().tolist() == [2, 1, 1]
        assert sim.household.nb_persons().tolist() == [3, 1]
