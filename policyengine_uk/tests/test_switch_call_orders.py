"""Dated reform switches in calls that come in an unusual order."""

import pytest
from policyengine_core.model_api import Variable
from policyengine_core.reforms import Reform, set_parameter

from policyengine_uk import Simulation
from policyengine_uk.reforms.cps.marriage_tax_reforms import (
    expanded_ma_reform,
    marriage_neutral_it_reform,
)
from policyengine_uk.utils.scenario import Scenario

CHARGE = "gov.contrib.conservatives.cb_hitc_household"
CPS = "gov.contrib.cps.marriage_tax_reforms."
RATE = CPS + "expanded_ma.ma_rate"
NEUTRAL = CPS + "marriage_neutral_it.neutralise_income_tax"


def family(first=45_000, second=45_000, age=5):
    people = {
        "a": {"age": {2026: 40}, "employment_income": {2026: first}},
        "b": {"age": {2026: 40}, "employment_income": {2026: second}},
    }
    if age is not None:
        people["child"] = {"age": {2026: age}}
    return {
        "people": people,
        "benunits": {"family": {"members": list(people), "is_married": {2026: True}}},
        "households": {"home": {"members": list(people), "country": {2026: "ENGLAND"}}},
    }


class HalfTheCharge(Reform):
    """Halves whatever charge stands when it is applied."""

    def apply(self):
        earlier = self.variables["CB_HITC"].get_formula("2026")

        class CB_HITC(Variable):
            defined_for = "is_liable_for_child_benefit_charge"

            def formula(person, period, parameters):
                return 0.5 * earlier(person, period, parameters)

        self.update_variable(CB_HITC)


# Half of £12,570, rounded up to £10, moves to the higher earner: 20% x
# (£30,000 - £12,570) - 20% x £6,290. The split of £70,000 leaves two basic
# rate taxpayers on £35,000 each.
@pytest.mark.parametrize(
    "reform, setting, situation, expected",
    [
        (expanded_ma_reform, {RATE: 0.5}, family(30_000, 0, None), 2_228),
        (marriage_neutral_it_reform, {NEUTRAL: True}, family(70_000, 0, 0), 8_972),
    ],
    ids=["expanded", "neutral"],
)
def test_a_marriage_class_and_its_setting_in_a_later_call(
    reform, setting, situation, expected
):
    simulation = Simulation(situation=situation, reform=reform)
    simulation.apply_reform(setting)
    assert simulation.calculate("income_tax", 2026).sum() == pytest.approx(expected)
    # A further call finds the simulation in order.
    simulation.apply_reform({"gov.hmrc.income_tax.rates.uk[0].rate": 0.2})
    assert simulation.calculate("income_tax", 2026).sum() == pytest.approx(expected)


@pytest.mark.parametrize(
    "switch, situation, name, expected",
    [
        (CHARGE, family(), "CB_HITC", 1_406),
        (NEUTRAL, family(70_000, 0, 0), "income_tax", 8_972),
    ],
    ids=["charge", "neutral"],
)
def test_a_scenario_applied_before_the_data_loads(switch, situation, name, expected):
    def before(simulation):
        Scenario.from_reform({switch: {"2026": True}}).apply(simulation)

    scenario = Scenario(simulation_modifier=before, applied_before_data_load=True)
    simulation = Simulation(situation=situation, scenario=scenario)
    assert simulation.calculate(name, 2026).sum() == pytest.approx(expected)


SWITCH_CLASS = set_parameter(CHARGE, True, period="year:2026:1")


@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize(
    "switch", [{CHARGE: {"2026": True}}, SWITCH_CLASS], ids=["dictionary", "class"]
)
def test_a_tuple_applies_in_order(switch, late):
    changes = (switch, HalfTheCharge)
    simulation = Simulation(situation=family(), reform=None if late else changes)
    if late:
        simulation.apply_reform(changes)
    # 52 x £27.05 in whole pounds is £1,406, and half of it £703.
    assert simulation.calculate("CB_HITC", 2026).sum() == pytest.approx(703)


@pytest.mark.parametrize(
    "setting", [{RATE: 0.5}, {NEUTRAL: True}], ids=["expanded", "neutral"]
)
def test_a_later_call_after_a_branch_switched_its_shared_system(setting):
    simulation = Simulation(situation=family(30_000, 0, None))
    simulation.get_branch("trial").apply_reform(setting)
    simulation.apply_reform({"gov.hmrc.income_tax.rates.uk[0].rate": 0.2})
    assert simulation.calculate("income_tax", 2026).sum() >= 0
