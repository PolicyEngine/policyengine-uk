import pytest
from policyengine_core.reforms import set_parameter

from policyengine_uk import Simulation
from policyengine_uk.reforms.cps.marriage_tax_reforms import (
    expanded_ma_reform,
    marriage_neutral_it_reform,
)
from policyengine_uk.tests.test_late_switches import (
    BUDGET,
    CHARGE,
    CPS,
    EXPANDED,
    NEUTRAL,
    REPORTED,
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


@pytest.mark.parametrize("path", [NEUTRAL, EXPANDED, REPORTED])
def test_late_end_requires_rebuild(path):
    sim = Simulation(situation=family(), reform={path: True})
    with pytest.raises(ValueError, match=path):
        sim.apply_reform({path: {"2027": False}})
    assert sim.tax_benefit_system.parameters.get_child(path)(2027)
    assert tax(Simulation(situation=family()), 2027) == 17_142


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


@pytest.mark.parametrize("route", ["scenario", "runtime"])
@pytest.mark.parametrize("path", [NEUTRAL, BUDGET])
def test_refusal_is_repeatable(path, route):
    sim = Simulation(situation=family())
    parameters = sim.tax_benefit_system.parameters
    spending = parameters.get_child(BUDGET)(2027)
    changes = {
        CHARGE: {"2026": True},
        path: {"2027": spending + 10 if path == BUDGET else True},
    }
    for _ in range(2):
        with pytest.raises(ValueError, match=path):
            apply(sim, changes, route)
        assert not parameters.get_child(CHARGE)(2026)
        assert sim.tax_benefit_system.parameters is parameters
        assert not parameters.get_child(NEUTRAL)(2027)
        assert parameters.get_child(BUDGET)(2027) == spending
        assert tax(sim) == 16_135


@pytest.mark.parametrize("path", [NEUTRAL, EXPANDED])
def test_age_limit_requires_rebuild(path):
    limit = path.rsplit(".", 1)[0] + ".max_child_age"
    sim = Simulation(situation=family(age=9), reform={path: True})
    with pytest.raises(ValueError, match=limit):
        sim.apply_reform({limit: 5})
    rebuilt = Simulation(situation=family(age=9), reform={path: True, limit: 5})
    assert tax(rebuilt) == 16_135


@pytest.mark.parametrize("path", [NEUTRAL, EXPANDED, REPORTED, RATE])
def test_later_start_warning(path):
    with pytest.raises(ValueError, match="2025.*a year early"):
        Simulation(
            situation=family(), reform={path: {"2026": 0.5 if path == RATE else True}}
        )


def test_end_dated_rate():
    sim = Simulation(
        situation=family(30_000), reform={RATE: {"2025": 0.5, "2026": 0.5}}
    )
    assert tax(sim) == (30_000 - 12_570 - 6290) * 0.2
    sim.apply_reform({RATE: {"2025": 0.1}})
    assert tax(sim) == (30_000 - 12_570 - 1260) * 0.2


def test_tuple_checked_before_first_write():
    sim = Simulation(situation=family())
    changes = ({CHARGE: {"2026": True}}, set_parameter(NEUTRAL, True, period="2026"))
    with pytest.raises(ValueError, match=NEUTRAL):
        sim.apply_reform(changes)
    parameters = sim.tax_benefit_system.parameters
    assert not parameters.get_child(CHARGE)(2026)
    assert not parameters.get_child(NEUTRAL)(2026)


def test_expanded_allowance_with_class_in_scenario():
    from policyengine_uk.utils.scenario import Scenario

    scenario = Scenario.from_reform(({EXPANDED: {"2026": True}}, expanded_ma_reform))
    sim = Simulation(situation=family(), scenario=scenario)
    assert tax(sim) == 16_135 - 1260 * 0.2
