import pytest
from policyengine_core.reforms import Reform, set_parameter

from policyengine_uk import Simulation, system
from policyengine_uk.utils.scenario import Scenario

CHARGE = "gov.contrib.conservatives.cb_hitc_household"


def couple():
    people = {
        "a": {"age": {2026: 40}, "employment_income": {2026: 45_000}},
        "b": {"age": {2026: 40}, "employment_income": {2026: 45_000}},
        "child": {"age": {2026: 5}},
    }
    return {
        "people": people,
        "benunits": {"family": {"members": list(people)}},
        "households": {"home": {"members": list(people), "country": {2026: "ENGLAND"}}},
    }


def test_child_benefit_charge_switched_on_late():
    simulation = Simulation(situation=couple())
    assert simulation.calculate("CB_HITC", 2026).sum() == 0
    simulation.apply_reform({CHARGE: {"2026-01-01": True}})
    # £90,000 combined exceeds £80,000. Floor 52 x £27.05.
    assert simulation.calculate("CB_HITC", 2026).sum() == 1_406
    simulation.apply_reform({CHARGE: {"2026-01-01": False}})
    assert simulation.calculate("CB_HITC", 2026).sum() == 0


CPS = "gov.contrib.cps.marriage_tax_reforms."
EXPANDED = CPS + "expanded_ma.remove_income_condition"
NEUTRAL = CPS + "marriage_neutral_it.neutralise_income_tax"
BONUS = "gov.contrib.scotland.scottish_child_payment.in_effect"
REPORTED = "gov.contrib.policyengine.disable_simulated_benefits"
BUDGET = "gov.dhsc.spending"


def apply(simulation, changes, route):
    if route == "scenario":
        Scenario.from_reform(changes).apply(simulation)
    else:
        simulation.apply_reform(changes)


@pytest.mark.parametrize("route", ["scenario", "constructor"])
def test_dated_charge(route):
    changes = {CHARGE: {"2026-01-01": True}}
    if route == "constructor":
        simulation = Simulation(situation=couple(), reform=changes)
    else:
        simulation = Simulation(situation=couple())
        apply(simulation, changes, route)
    assert simulation.calculate("CB_HITC", 2026).sum() == 1_406
    assert simulation.baseline.calculate("CB_HITC", 2026).sum() == 0


@pytest.mark.parametrize("route", ["scenario", "runtime", "constructor"])
def test_baby_bonus(route):
    situation = {
        "people": {"parent": {"age": {2027: 30}}, "baby": {"age": {2027: 0}}},
        "benunits": {
            "family": {"members": ["parent", "baby"], "universal_credit": {2027: 5000}}
        },
        "households": {
            "home": {"members": ["parent", "baby"], "region": {2027: "SCOTLAND"}}
        },
    }
    changes = {BONUS: {"2027-01-01": True}}
    if route == "constructor":
        simulation = Simulation(situation=situation, reform=changes)
    else:
        simulation = Simulation(situation=situation)
        assert simulation.calculate("scottish_child_payment", 2027)[1] == pytest.approx(
            52 * 29.20
        )
        apply(simulation, changes, route)
    assert simulation.calculate("scottish_child_payment", 2027)[1] == 52 * 40


@pytest.mark.parametrize("route", ["scenario", "runtime"])
@pytest.mark.parametrize("path", [EXPANDED, NEUTRAL, REPORTED, BUDGET])
def test_late_switch_requires_rebuild(path, route):
    simulation = Simulation(situation=couple())
    year = 2027 if path == BUDGET else 2026
    value = system.parameters.gov.dhsc.spending(year) + 10 if path == BUDGET else True
    with pytest.raises(
        ValueError,
        match=path + rf".*Simulation\(.*reform=.*{year if path == BUDGET else 2025}",
    ):
        apply(simulation, {path: {f"{year}-01-01": value}}, route)


@pytest.mark.parametrize("route", ["day", "month", "set_parameter", "class"])
@pytest.mark.parametrize("path,year", [(REPORTED, 2025), (BUDGET, 2027)])
def test_input_switch_after_inputs_are_set(path, year, route):
    value = system.parameters.gov.dhsc.spending(year) + 10 if path == BUDGET else True
    if route == "class":

        class change(Reform):
            def apply(self):
                self.parameters.get_child(path).update(period=str(year), value=value)

        reform = change
    elif route == "set_parameter":
        reform = set_parameter(path, value, period=str(year))
    else:
        key = f"{year}-01-01" if route == "day" else f"{year}-01"
        reform = {path: {key: value}}
    with pytest.raises(
        ValueError,
        match=path + rf".*Simulation\(.*reform=.*{year if path == BUDGET else 2025}",
    ):
        Simulation(situation=couple(), reform=reform)


def test_whole_year_inputs_still_work():
    situation = {
        "people": {
            "adult": {
                "age": {2025: 40},
                "esa_income_reported": {2025: 100},
                "nhs_spending": {2027: 1_000_000_000},
            }
        }
    }
    simulation = Simulation(
        situation=situation,
        reform={
            REPORTED: {"2025": True},
            BUDGET: {"2027": system.parameters.gov.dhsc.spending(2027) + 10},
        },
    )
    assert len(simulation.get_known_periods("esa_income")) == 10
    assert simulation.calculate("esa_income", 2025)[0] == 100
    # One person receives all of the additional £10bn.
    assert simulation.calculate("nhs_spending", 2027)[0] == pytest.approx(
        11_000_000_000
    )
