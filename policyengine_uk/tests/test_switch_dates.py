import pytest

from policyengine_uk import Simulation
from policyengine_uk.reforms.cps.marriage_tax_reforms import (
    expanded_ma_reform,
    marriage_neutral_it_reform,
)
from policyengine_uk.tests.test_late_switches import (
    CHARGE,
    CPS,
    EXPANDED,
    NEUTRAL,
    apply,
    couple,
)

RATE = CPS + "expanded_ma.ma_rate"


def family(first=70_000, second=0, age=0):
    situation = couple()
    people = situation["people"]
    people["a"]["employment_income"][2026] = first
    people["b"]["employment_income"][2026] = second
    people["child"]["age"][2026] = age
    situation["benunits"]["family"]["is_married"] = {2026: True}
    return situation


def tax(simulation, year=2026):
    return round(float(simulation.calculate("income_tax", year).sum()))


@pytest.mark.parametrize("built", [False, True])
def test_charge_ends_in_2027(built):
    changes = {"2025": True, "2026": True} if built else True
    sim = Simulation(situation=family(45_000, 45_000), reform={CHARGE: changes})
    assert sim.calculate("CB_HITC", 2026).sum() == 1406
    if not built:
        assert sim.calculate("CB_HITC", 2027).sum() == 1455
        sim.apply_reform({CHARGE: {"2027": False}})
    assert sim.calculate("CB_HITC", 2027).sum() == 0
    assert tax(sim, 2027) == 13_510


@pytest.mark.parametrize("route", ["constructor", "runtime", "scenario"])
def test_switch_with_own_class(route):
    changes = ({NEUTRAL: {"2026": True}}, marriage_neutral_it_reform)
    if route == "constructor":
        sim = Simulation(situation=family(), reform=changes)
    else:
        sim = Simulation(situation=family())
        apply(sim, changes, route)
    # Two basic-rate taxpayers on £35,000 each.
    assert tax(sim) == 2 * (35_000 - 12_570) * 0.2


def test_return_to_default_rate():
    sim = Simulation(situation=family(30_000), reform={RATE: 0.5})
    sim.apply_reform({RATE: 0.1})
    assert tax(sim) == (30_000 - 12_570 - 1260) * 0.2


def test_end_dated_rate():
    sim = Simulation(
        situation=family(30_000), reform={RATE: {"2025": 0.5, "2026": 0.5}}
    )
    assert tax(sim) == (30_000 - 12_570 - 6290) * 0.2
    sim.apply_reform({RATE: {"2025": 0.1}})
    assert tax(sim) == (30_000 - 12_570 - 1260) * 0.2


def test_expanded_allowance_with_class_in_scenario():
    from policyengine_uk.utils.scenario import Scenario

    scenario = Scenario.from_reform(({EXPANDED: {"2026": True}}, expanded_ma_reform))
    sim = Simulation(situation=family(), scenario=scenario)
    assert tax(sim) == 16_135 - 1260 * 0.2


def welsh_family():
    situation = family(47_000, 38_000, 9)
    situation["households"]["home"]["country"][2026] = "WALES"
    return situation


@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize("own_first", [False, True])
def test_caller_charge_wins(late, own_first):
    from policyengine_core.reforms import Reform
    from policyengine_core.model_api import Variable

    class CB_HITC(Variable):
        defined_for = "is_higher_earner"

        def formula(person, period, parameters):
            return person("is_higher_earner", period) * 250

    class FlatCharge(Reform):
        def apply(self):
            self.update_variable(CB_HITC)

    changes = ({CHARGE: {"2026": True}}, FlatCharge)
    if own_first:
        changes = changes[::-1]
    sim = Simulation(situation=welsh_family(), reform=None if late else changes)
    if late:
        sim.apply_reform(changes)
    assert sim.calculate("CB_HITC", 2026).sum() == pytest.approx(250, abs=0.01)


@pytest.mark.parametrize("path", [NEUTRAL, EXPANDED])
def test_late_marriage_switch_matches_construction(path):
    changes = {path: {"2026": True}}
    sim = Simulation(situation=family())
    sim.apply_reform(changes)
    built = Simulation(situation=family(), reform=changes)
    assert sim.calculate("income_tax", 2026).sum() == pytest.approx(
        built.calculate("income_tax", 2026).sum(), abs=0.01
    )


@pytest.mark.parametrize("route", ["clone", "branch", "scenario", "class"])
def test_late_welsh_charge_for_one_year(route):
    from policyengine_core.reforms import Reform

    class Switch(Reform):
        def apply(self):
            self.parameters.get_child(CHARGE).update(period="2026", value=True)

    parent = Simulation(situation=welsh_family())
    if route == "clone":
        sim = parent.clone()
    elif route == "branch":
        sim = parent.get_branch("trial", clone_system=True)
    else:
        sim = parent
    assert sim.calculate("CB_HITC", 2026).sum() == pytest.approx(0, abs=0.01)
    one_year = {CHARGE: {"2026-01-01.2026-12-31": True}}
    apply(sim, Switch if route == "class" else one_year, route)
    # £85,000 exceeds £80,000. Floor £27.05 x 52 to whole pounds.
    assert sim.calculate("CB_HITC", 2026).sum() == pytest.approx(1406, abs=0.01)
    assert sim.calculate("CB_HITC", 2027).sum() == pytest.approx(0, abs=0.01)
    if sim is not parent:
        assert not parent.tax_benefit_system.parameters.get_child(CHARGE)(2026)
        assert parent.calculate("CB_HITC", 2026).sum() == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize("separate", [False, True])
def test_two_late_switches_match_construction(separate):
    changes = ({CHARGE: {"2026": True}}, {NEUTRAL: {"2026": True}})
    sim = Simulation(situation=family(85_000))
    if separate:
        for change in changes:
            sim.apply_reform(change)
    else:
        sim.apply_reform(changes)
    built = Simulation(situation=family(85_000), reform=changes)
    for name in ("CB_HITC", "income_tax"):
        assert sim.calculate(name, 2026) == pytest.approx(
            built.calculate(name, 2026), abs=0.01
        )


@pytest.mark.parametrize("route", ["scenario", "runtime"])
def test_failed_modifier_releases_definitions(route):
    from policyengine_core.reforms import Reform

    class Broken(Reform):
        def apply(self):
            raise RuntimeError("interrupted")

    sim = Simulation(situation=welsh_family())
    with pytest.raises(RuntimeError, match="interrupted"):
        apply(sim, ({CHARGE: {"2026": True}}, Broken), route)
    assert sim._variables_before_modifier is None
    assert sim._definitions_before_modifier is None
    sim.apply_reform({CHARGE: {"2026": True}})
    assert sim.calculate("CB_HITC", 2026).sum() == pytest.approx(1406, abs=0.01)
