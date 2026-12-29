"""Saved policies naming unread benefit disregards get directions (#3270).

No formula used these eight parameters, and the law does not give their figures.
A reform that still names one fails with directions instead of running without
any effect.
"""

import copy
import re
from collections import UserDict
from types import MappingProxyType
from unittest.mock import Mock

import pytest
from policyengine_core.parameters import Parameter
from policyengine_core.reforms import Reform, set_parameter

from policyengine_uk import Simulation
from policyengine_uk.scenarios.uc_reform import LCWRA_AMOUNT
from policyengine_uk.system import system
from policyengine_uk.utils.parameters import (
    REMOVED_PARAMETERS,
    RemovedParameterNode,
)
from policyengine_uk.utils.scenario import DatedReform, Scenario

LONE_PARENT = "gov.dwp.housing_benefit.means_test.income_disregard.lone_parent"
JSA_PENSION = "gov.dwp.JSA.contrib.pension_disregard"
STANDARD = "housing_benefit_special_earnings_disregard"
TOTAL = "housing_benefit_applicable_income_disregard"
ESA_WORK = (
    "gov.dwp.ESA.exempt_work.lower_earnings_limit",
    "gov.dwp.ESA.exempt_work.higher_earnings_limit_minimum_wage_hours",
    "gov.dwp.ESA.income.income_disregard_couple",
)
DIRECTIONS = {
    "gov.dwp.ESA.income.earn_disregard": ESA_WORK,
    "gov.dwp.ESA.income.income_disregard_lone_parent": ESA_WORK,
    "gov.dwp.ESA.income.income_disregard_single": ESA_WORK,
    "gov.dwp.ESA.income.pension_disregard": (JSA_PENSION,),
    "gov.dwp.LHA.means_test.income_disregard_lone": (LONE_PARENT,),
    "gov.dwp.LHA.means_test.income_disregard_lone_parent": (LONE_PARENT,),
    "gov.dwp.LHA.means_test.pension_disregard": (JSA_PENSION,),
    "gov.dwp.income_support.means_test.pension_disregard": (JSA_PENSION,),
}
# A lone parent, a council tenant who keeps an existing Housing Benefit award and
# doesn't claim Universal Credit. She works 16 hours a week at £12.50 an hour:
# £200 a week, £10,400 a year, too little for income tax or National Insurance.
SITUATION = {
    "people": {
        "parent": {
            "age": {2025: 40},
            "weekly_hours": {2025: 16},
            "employment_income": {2025: 10_400},
            "housing_benefit_reported": {2025: 5_000},
        },
        "child": {"age": {2025: 5}},
    },
    "benunits": {
        "benunit": {
            "members": ["parent", "child"],
            "would_claim_uc": {2025: False},
        }
    },
    "households": {
        "household": {
            "members": ["parent", "child"],
            "rent": {2025: 9_000},
            "tenure_type": {2025: "RENT_FROM_COUNCIL"},
        }
    },
}


@pytest.fixture(scope="module", autouse=True)
def reuse_country_model():
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "policyengine_uk.simulation.CountryTaxBenefitSystem", system.clone
        )
        yield


@pytest.fixture(scope="module")
def baseline():
    return Simulation(situation=SITUATION)


@pytest.mark.parametrize("entry_point", ["core_reform", "scenario_reform"])
@pytest.mark.parametrize("path", DIRECTIONS)
def test_removed_disregards_give_directions(baseline, path, entry_point):
    simulation = baseline.clone()
    saved = {path: {"2025": 40}}
    with pytest.raises(ValueError) as error:
        if entry_point == "core_reform":
            Reform.from_dict(saved)(simulation.tax_benefit_system)
        else:
            Scenario.from_reform(saved).apply(simulation)
    message = str(error.value)
    assert f"{path} has been removed" in message
    assert "No benefit formula used it" in message
    for replacement in DIRECTIONS[path]:
        assert replacement in message


@pytest.mark.parametrize("path", DIRECTIONS)
def test_removed_disregards_stay_discoverable(baseline, path):
    parent_path, name = path.rsplit(".", 1)
    parent = baseline.tax_benefit_system.parameters.get_child(parent_path)
    alias = parent.children[name]
    assert isinstance(alias, RemovedParameterNode)
    assert alias.metadata["removed"] is True


@pytest.mark.parametrize(
    "path,amount",
    [
        (LONE_PARENT, 25),  # SI 2006/213 Sch 4 para 4
        (JSA_PENSION, 50),  # SI 2013/378 reg 51(1)
        (ESA_WORK[0], 20),  # SI 2008/794 reg 45(2)
        (ESA_WORK[1], 16),  # SI 2008/794 reg 45(4)
        (ESA_WORK[2], 20),  # SI 2008/794 Sch 7 para 6
    ],
)
def test_the_directions_name_parameters_with_the_legal_figures(baseline, path, amount):
    assert baseline.tax_benefit_system.parameters.get_child(path)("2025") == amount


def test_the_housing_benefit_directions_name_the_figure_that_is_read(baseline):
    # Net earnings are 16 x £12.50 = £200 a week. The disregard is £25 a week,
    # 25 x 52 = £1,300 a year. A reform to £40 a week makes it 40 x 52 = £2,080.
    # The £17.10 a week for working 16 hours is on top: 42.10 x 52 = £2,189.20
    # and 57.10 x 52 = £2,969.20.
    simulation = baseline.clone()
    assert baseline.calculate("housing_benefit", 2025)[0] > 0
    assert baseline.calculate("universal_credit", 2025)[0] == 0
    assert not baseline.calculate("housing_benefit_on_passporting_benefit", 2025)[0]
    assert baseline.calculate("housing_benefit_net_earnings", 2025)[0] == 10_400
    assert baseline.calculate(STANDARD, 2025)[0] == 1_300
    assert baseline.calculate(TOTAL, 2025)[0] == pytest.approx(2_189.20, abs=0.01)
    Scenario(parameter_changes={LONE_PARENT: 40}).apply(simulation)
    assert simulation.calculate(STANDARD, 2025)[0] == 2_080
    assert simulation.calculate(TOTAL, 2025)[0] == pytest.approx(2_969.20, abs=0.01)


def _set_parameter(changes):
    path, value = next(iter(changes.items()))
    return set_parameter(path, value.get("2025", 40), period="2025")


# A reform of two parts, each a dictionary of changes, in each form that says
# what it changes.
FORMS = {
    "dictionary": lambda first, second: {**first, **second},
    "from_dict": lambda first, second: Reform.from_dict({**first, **second}),
    "from_dict_of_a_mapping": lambda first, second: Reform.from_dict(
        MappingProxyType({**first, **second})
    ),
    "tuple": lambda first, second: (first, (Reform.from_dict(second),)),
    "tuple_with_set_parameter": lambda first, second: (first, _set_parameter(second)),
}
ROUTES = {
    "apply_reform": lambda simulation, reform: simulation.apply_reform(reform),
    "apply_reform_set": lambda simulation, reform: (
        simulation.tax_benefit_system.apply_reform_set(reform)
    ),
    "scenario": lambda simulation, reform: Scenario.from_reform(reform).apply(
        simulation
    ),
}
# Each way to give a built simulation a reform that says what it changes.
WAYS = {
    f"{route}-{form}": lambda simulation, first, second, give=give, make=make: give(
        simulation, make(first, second)
    )
    for route, give in ROUTES.items()
    for form, make in FORMS.items()
}
WAYS["modify_parameters"] = lambda simulation, first, second: (
    simulation.tax_benefit_system.modify_parameters({**first, **second})
)
WAYS["apply_parameter_changes"] = lambda simulation, first, second: (
    simulation.apply_parameter_changes({**first, **second})
)
VALID = {LONE_PARENT: {"2025": 40}}


def parameters_and_arrays(simulation):
    """Every parameter value, the baseline copy's too, and every stored array."""
    parameters = [
        (node.name, [(entry.instant_str, entry.value) for entry in node.values_list])
        for node in simulation.tax_benefit_system.parameters.get_descendants()
        if isinstance(node, Parameter)
    ]
    arrays = {}
    for variable in simulation.tax_benefit_system.variables:
        holder = simulation.get_holder(variable)
        for period in holder.get_known_periods():
            array = holder.get_array(period)
            arrays[variable, str(period)] = (array.dtype, array.tobytes())
    return parameters, arrays


def assert_refused_without_change(baseline, give):
    """``give(simulation, changes)`` refuses every removed name, and the
    simulation then holds and calculates what it did before."""
    simulation = baseline.clone()
    awards = ["housing_benefit", STANDARD, TOTAL]
    before_awards = [simulation.calculate(name, 2025).tobytes() for name in awards]
    before = parameters_and_arrays(simulation)
    tree = simulation.tax_benefit_system.parameters
    for path in REMOVED_PARAMETERS:
        for name in (path, f"baseline.{path}"):
            for entry in ({"2025": 40}, {}):
                with pytest.raises(
                    ValueError, match=re.escape(f"{name} has been removed")
                ):
                    give(simulation, {name: entry})
    assert simulation.tax_benefit_system.parameters is tree
    assert parameters_and_arrays(simulation) == before
    simulation.drop_computed_arrays()
    after_awards = [simulation.calculate(name, 2025).tobytes() for name in awards]
    assert after_awards == before_awards


@pytest.mark.parametrize("way", WAYS)
def test_a_reform_that_names_a_removed_parameter_changes_nothing(baseline, way):
    # The valid change comes first, so it would be in place when the removed
    # parameter fails.
    assert_refused_without_change(
        baseline, lambda simulation, removed: WAYS[way](simulation, VALID, removed)
    )


@pytest.mark.parametrize("field", ["parameter_changes", "dated_reforms"])
def test_a_scenario_that_names_a_removed_parameter_changes_nothing(baseline, field):
    def give(simulation, removed):
        changes = {LONE_PARENT: 40}
        dated = None
        if field == "parameter_changes":
            changes |= removed
        else:
            dated = [DatedReform(reading="reform_dict", changes=removed)]
        Scenario(parameter_changes=changes, dated_reforms=dated).apply(simulation)

    assert_refused_without_change(baseline, give)


def test_a_refused_scenario_does_not_repeat_an_earlier_warning(baseline):
    # The simulation notes that it has warned about this amount. A scenario that
    # is refused for a removed name leaves the note as it is.
    simulation = baseline.clone()
    simulation._uc_health_amount_warning_emitted = True
    changes = {LCWRA_AMOUNT: 500, "gov.dwp.ESA.income.earn_disregard": 40}
    with pytest.raises(ValueError, match="earn_disregard has been removed"):
        Scenario(parameter_changes=changes).apply(simulation)
    assert simulation._uc_health_amount_warning_emitted


@pytest.mark.parametrize("entry", [{"2025": 40}, {}], ids=["value", "empty"])
@pytest.mark.parametrize("form", [*FORMS, "scenario"])
def test_a_simulation_is_not_built_with_a_removed_parameter(form, entry):
    path = "gov.dwp.income_support.means_test.pension_disregard"
    for name in (path, f"baseline.{path}"):
        with pytest.raises(ValueError, match=re.escape(f"{name} has been removed")):
            if form == "scenario":
                changes = {**VALID, name: entry}
                Simulation(
                    situation=SITUATION, scenario=Scenario(parameter_changes=changes)
                )
            else:
                reform = FORMS[form](VALID, {name: entry})
                Simulation(situation=SITUATION, reform=reform)


@pytest.mark.parametrize("way", WAYS)
def test_a_reform_of_the_live_parameter_still_applies(baseline, way):
    simulation = baseline.clone()
    WAYS[way](simulation, VALID, VALID)
    simulation.drop_computed_arrays()
    assert simulation.calculate(STANDARD, 2025)[0] == 2_080


@pytest.mark.parametrize("route", ROUTES)
def test_a_class_written_in_code_may_describe_itself_with_a_removed_name(
    baseline, route
):
    # The name in ``parameter_values`` is a note. ``apply`` changes only the
    # live parameter.
    class Described(Reform):
        parameter_values = {"gov.dwp.ESA.income.earn_disregard": {"2025": 40}}

        def apply(self):
            self.parameters.get_child(LONE_PARENT).update(period="2025", value=40)

    simulation = baseline.clone()
    ROUTES[route](simulation, Described)
    simulation.tax_benefit_system.reset_parameter_caches()
    simulation.drop_computed_arrays()
    assert simulation.calculate(STANDARD, 2025)[0] == 2_080


@pytest.mark.parametrize("code", ["callback", "class", "scenario_modifier"])
def test_code_stops_when_it_reaches_a_removed_parameter(baseline, code):
    # What code changes is known only as it runs, so what it did before it
    # reached the removed parameter stays, as with any other error in it.
    def change(parameters):
        parameters.get_child(LONE_PARENT).update(period="2025", value=40)
        parameters.get_child("gov.dwp.ESA.income.earn_disregard")
        return parameters

    class Written(Reform):
        def apply(self):
            change(self.parameters)

    simulation = baseline.clone()
    system = simulation.tax_benefit_system
    with pytest.raises(ValueError, match="earn_disregard has been removed"):
        if code == "callback":
            system.modify_parameters(change)
        elif code == "class":
            simulation.apply_reform(Written)
        else:
            Scenario(
                simulation_modifier=lambda simulation: change(
                    simulation.tax_benefit_system.parameters
                )
            ).apply(simulation)
    assert system.parameters.get_child(LONE_PARENT)("2025") == 40


@pytest.mark.parametrize("nested", [False, True], ids=["tuple", "sum"])
@pytest.mark.parametrize("path", DIRECTIONS)
def test_a_saved_scenario_is_checked_again_before_it_applies(baseline, path, nested):
    # The proxy shows later changes to the dictionary behind it, so the class
    # names nothing removed when the scenario is made, and does when it applies.
    changes = {}
    generated = Reform.from_dict(MappingProxyType(changes))
    if nested:
        scenario = (
            Scenario(parameter_changes={LONE_PARENT: 40})
            + Scenario.from_reform(generated)
            + Scenario.from_reform(VALID)
        )
    else:
        scenario = Scenario.from_reform((VALID, generated))
    changes[path] = {"2025": 40}
    simulation = baseline.clone()
    simulation.calculate(STANDARD, 2025)
    before = parameters_and_arrays(simulation)
    with pytest.raises(ValueError, match=re.escape(f"{path} has been removed")):
        scenario.apply(simulation)
    assert parameters_and_arrays(simulation) == before
    simulation.drop_computed_arrays()
    assert simulation.calculate(STANDARD, 2025)[0] == 1_300


def test_a_saved_scenario_still_follows_a_valid_later_change(baseline):
    changes = {}
    scenario = Scenario.from_reform(Reform.from_dict(MappingProxyType(changes)))
    changes.update(VALID)
    simulation = baseline.clone()
    scenario.apply(simulation)
    assert simulation.calculate(STANDARD, 2025)[0] == 2_080


@pytest.mark.parametrize("key", [2025, "gov.dwp.ESA.income.earn_disregard"])
def test_a_callback_that_is_also_a_mapping_still_runs(baseline, key):
    # Core calls it, since it is not a dict, so its keys are its own affair.
    class Rates(UserDict):
        def __call__(self, parameters):
            parameters.get_child(LONE_PARENT).update(period="2025", value=self[key])
            return parameters

    simulation = baseline.clone()
    simulation.tax_benefit_system.modify_parameters(Rates({key: 40}))
    simulation.drop_computed_arrays()
    assert simulation.calculate(STANDARD, 2025)[0] == 2_080


@pytest.mark.parametrize("path", DIRECTIONS)
def test_a_copied_scenario_is_checked_for_what_its_modifier_applies(baseline, path):
    # The copy's fields are its own, but its modifier still applies the
    # reforms of the original, which is edited after the copy was made.
    original = Scenario.from_reform((VALID, {JSA_PENSION: {"2025": 60}}))
    copied = copy.deepcopy(original)
    alone = Scenario(simulation_modifier=original.simulation_modifier)
    original.dated_reforms[1].changes[path] = {"2025": 40}
    simulation = baseline.clone()
    before = parameters_and_arrays(simulation)
    for scenario in (original, copied, alone):
        with pytest.raises(ValueError, match=re.escape(f"{path} has been removed")):
            scenario.apply(simulation)
        assert parameters_and_arrays(simulation) == before


def test_scenarios_of_any_callable_still_add_up(baseline):
    # A mock answers to every attribute name.
    first, second = Mock(), []
    scenario = Scenario(simulation_modifier=first) + Scenario(
        simulation_modifier=second.append
    )
    simulation = baseline.clone()
    scenario.apply(simulation)
    first.assert_called_once_with(simulation)
    assert second == [simulation]
