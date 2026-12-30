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
ALLOWANCE = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
EXPANDED = CPS + "expanded_ma.remove_income_condition"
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


BONUS = "gov.contrib.scotland.scottish_child_payment.in_effect"


def scottish_family():
    members = ["parent", "baby"]
    return {
        "people": {"parent": {"age": {2027: 30}}, "baby": {"age": {2027: 0}}},
        "benunits": {"family": {"members": members, "universal_credit": {2027: 5_000}}},
        "households": {"home": {"members": members, "region": {2027: "SCOTLAND"}}},
    }


class HalfThePayment(Reform):
    """Halves whatever payment stands when it is applied."""

    def apply(self):
        earlier = self.variables["scottish_child_payment"].get_formula("2027")

        class scottish_child_payment(Variable):
            def formula(person, period, parameters):
                return 0.5 * earlier(person, period, parameters)

        self.update_variable(scottish_child_payment)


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


@pytest.mark.parametrize(
    "switch",
    [{BONUS: {"2027": True}}, set_parameter(BONUS, True, period="year:2027:1")],
    ids=["dictionary", "class"],
)
def test_the_constructor_applies_a_tuple_in_order(switch):
    simulation = Simulation(
        situation=scottish_family(), reform=(switch, HalfThePayment)
    )
    # Half of the proposed £40 a week. Half of the ordinary £29.20 is £759.20.
    payment = simulation.calculate("scottish_child_payment", 2027).sum()
    assert payment == pytest.approx(0.5 * 52 * 40)


def test_a_later_class_that_appends_to_the_sum_in_place():
    class LongerList(Reform):
        def apply(self):
            self.variables["allowances"].adds.append(ALLOWANCE)

    simulation = Simulation(situation=family(70_000, 0, None))
    simulation.apply_reform({EXPANDED: {"2026": True}})
    simulation.apply_reform(LongerList)
    assert simulation.calculate("income_tax", 2026).sum() == pytest.approx(10_152)


def test_a_later_class_that_leaves_the_sum_alone():
    class NewLabel(Reform):
        def apply(self):
            class allowances(Variable):
                label = "allowances under another name"

            self.update_variable(allowances)

    simulation = Simulation(situation=family(70_000, 0, None))
    simulation.apply_reform({EXPANDED: {"2026": True}})
    tax = simulation.calculate("income_tax", 2026).sum()
    simulation.apply_reform(NewLabel)
    assert simulation.calculate("income_tax", 2026).sum() == tax


def test_a_tuple_on_a_branch_made_while_the_simulation_is_built():
    paid = []

    def modifier(simulation):
        branch = simulation.get_branch("trial")
        switch = set_parameter(BONUS, True, period="year:2027:1")
        branch.apply_reform((switch, HalfThePayment))
        paid.append(branch.calculate("scottish_child_payment", 2027).sum())

    Simulation(
        situation=scottish_family(), scenario=Scenario(simulation_modifier=modifier)
    )
    assert paid == [pytest.approx(0.5 * 52 * 40)]


def test_a_failed_call_changes_nothing_by_itself():
    class Broken(Reform):
        def apply(self):
            raise RuntimeError("interrupted")

    simulation = Simulation(situation=family())
    with pytest.raises(RuntimeError, match="interrupted"):
        simulation.apply_reform(({CHARGE: {"2026": True}}, Broken))
    assert simulation.calculate("CB_HITC", 2026).sum() == 0


# The class first and the switch in a later call is point 2 of #3914.
@pytest.mark.parametrize("switch_first, calls", [(True, 1), (True, 2), (False, 1)])
def test_a_late_switch_beside_a_class_that_extends_a_sum(switch_first, calls):
    class LongerList(Reform):
        def apply(self):
            terms = [*self.variables["allowances"].adds, ALLOWANCE]

            class allowances(Variable):
                adds = terms

            self.update_variable(allowances)

    changes = ({EXPANDED: {"2026": True}}, LongerList)
    simulation = Simulation(situation=family(70_000, 0, None))
    changes = changes if switch_first else changes[::-1]
    for change in [changes] if calls == 1 else changes:
        simulation.apply_reform(change)
    # Two allowances leave £44,860: £37,700 x 20% + £7,160 x 40% = £10,404. The
    # other spouse gives up £1,260 at 20%.
    assert simulation.calculate("income_tax", 2026).sum() == pytest.approx(10_152)


FULL = {EXPANDED: {"2026": True}, RATE: {"2026": 1.0}}


class NothingMoreToSubtract(Reform):
    """States ``subtracts`` alone. The couple has no such deduction."""

    def apply(self):
        class allowances(Variable):
            subtracts = ["other_deductions"]

        self.update_variable(allowances)


# The full transfer stays in the other list: 20% x (£30,000 - £25,140).
@pytest.mark.parametrize(
    "how", ["construction", "later", "clone", "scenario", "switch first", "class first"]
)
def test_a_class_that_states_one_list_leaves_the_other(how):
    built = {
        "construction": (FULL, NothingMoreToSubtract),
        "switch first": None,
        "class first": None,
    }.get(how, FULL)
    simulation = Simulation(situation=family(30_000, 0, None), reform=built)
    if how == "clone":
        simulation = simulation.clone()
    if how in ("later", "clone"):
        simulation.apply_reform(NothingMoreToSubtract)
    if how == "scenario":
        Scenario.from_reform(NothingMoreToSubtract).apply(simulation)
    if how == "switch first":
        simulation.apply_reform((FULL, NothingMoreToSubtract))
    if how == "class first":
        simulation.apply_reform((NothingMoreToSubtract, FULL))
    assert simulation.calculate("income_tax", 2026).sum() == pytest.approx(972)


@pytest.mark.parametrize("how", ["clone", "branch"])
def test_an_edit_on_a_copy_leaves_the_parent_alone(how):
    class LongerList(Reform):
        def apply(self):
            self.variables["allowances"].adds.append(ALLOWANCE)

    simulation = Simulation(
        situation=family(70_000, 0, None), reform={EXPANDED: {"2026": True}}
    )
    copied = (
        simulation.clone()
        if how == "clone"
        else simulation.get_branch("trial", clone_system=True)
    )
    copied.apply_reform(LongerList)
    simulation.apply_reform({"gov.hmrc.income_tax.rates.uk[0].rate": 0.2})
    assert copied.calculate("income_tax", 2026).sum() == pytest.approx(10_152)
    # £37,700 x 20% + £19,730 x 40% - £252.
    assert simulation.calculate("income_tax", 2026).sum() == pytest.approx(15_180)


@pytest.mark.parametrize("late", [False, True])
def test_a_cleared_formula_leaves_only_an_input(late):
    class InputOnly(Reform):
        def apply(self):
            self.variables["allowances"].formulas.clear()

    simulation = Simulation(
        situation=family(30_000, 0, None), reform=None if late else FULL
    )
    if late:
        simulation.apply_reform(FULL)
    simulation.apply_reform(InputOnly)
    assert simulation.calculate("allowances", 2026).sum() == 0
    assert simulation.calculate("income_tax", 2026).sum() == pytest.approx(6_000)


# £2,228 as above, and 2 x (£15,000 - £12,570) x 20%.
@pytest.mark.parametrize(
    "setting, expected",
    [({RATE: 0.5}, 2_228), ({NEUTRAL: True}, 972)],
    ids=["expanded", "neutral"],
)
def test_a_later_call_after_a_branch_switched_its_shared_system(setting, expected):
    simulation = Simulation(situation=family(30_000, 0, None))
    simulation.get_branch("trial").apply_reform(setting)
    simulation.apply_reform({"gov.hmrc.income_tax.rates.uk[0].rate": 0.2})
    assert simulation.calculate("income_tax", 2026).sum() == pytest.approx(expected)


# The proposal moves the unused £12,570 to the earner: 20% x (£30,000 - £25,140).
@pytest.mark.parametrize("how", ["dictionary", "tuple", "pair", "scenario"])
def test_an_unrelated_later_change_keeps_the_full_transfer(how):
    class NewLabel(Reform):
        def apply(self):
            class allowances(Variable):
                label = "allowances under another name"

            self.update_variable(allowances)

    simulation = Simulation(
        situation=family(30_000, 0, None),
        reform={EXPANDED: {"2026": True}, RATE: {"2026": 1.0}},
    )
    assert simulation.calculate("income_tax", 2026).sum() == pytest.approx(972)
    same = {"gov.hmrc.income_tax.rates.uk[0].rate": 0.2}
    if how == "scenario":
        Scenario(simulation_modifier=lambda sim: sim.apply_reform(NewLabel)).apply(
            simulation
        )
    else:
        simulation.apply_reform(
            {"dictionary": same, "tuple": (same,), "pair": (same, same)}[how]
        )
    assert simulation.calculate("income_tax", 2026).sum() == pytest.approx(972)
