"""Throwaway: other shapes of a late switch."""
import copy
import numpy as np
import pytest
from policyengine_core.reforms import set_parameter
from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario
from policyengine_uk.tests.test_structural_reform_periods import (
    NEUTRAL, HOUSEHOLD_HICBC, SCP, EXPAND, SPAN_YEARS, couple, money, equals,
    one_family_for_each_reform, switch_reform, scp_family,
)


def neutral_and_input(order):
    def modifier(sim):
        def switch():
            sim.tax_benefit_system.parameters.get_child(NEUTRAL).update(
                period="year:2027:1", value=True
            )
        def store():
            sim.set_input("employment_income", 2027, np.array([100_000.0, 0.0]))
        for step in (switch, store) if order else (store, switch):
            step()
    return modifier


@pytest.mark.parametrize("order", (True, False))
@pytest.mark.parametrize("before", (True, False))
def test_input_beside_switch(order, before):
    if before:
        pytest.skip("inputs need the data")
    sim = Simulation(
        situation=couple(years=SPAN_YEARS),
        scenario=Scenario(simulation_modifier=neutral_and_input(order)),
    )
    for again in range(3):
        equals(money(sim, "employment_income", 2027), [100_000, 0])
        equals(money(sim, "net_income", 2027), [50_000, 50_000])
        equals(money(sim, "net_income", 2026), [80_000, 0])
        if again == 0:
            sim.reset_calculations()
        else:
            sim = sim.clone()


@pytest.mark.parametrize("route", ("dict", "from_dict", "set_parameter", "class", "modifier"))
@pytest.mark.parametrize("before", (True, False))
def test_timing_reset_clone_branch(route, before):
    reform = switch_reform(route, "one-year")
    scenario = reform if route == "modifier" else Scenario.from_reform(reform)
    scenario.applied_before_data_load = before
    situation = one_family_for_each_reform()

    def figures(sim):
        return np.concatenate([
            np.concatenate([money(sim, v, y) for v in ("CB_HITC", "income_tax", "net_income", "scottish_child_payment")])
            for y in (2027, 2025, 2026)
        ])

    reference = figures(Simulation(
        situation=copy.deepcopy(situation),
        reform={p: {"2027": True} for p in (HOUSEHOLD_HICBC, EXPAND, NEUTRAL, SCP)},
    ))
    sim = Simulation(situation=situation, scenario=scenario)
    np.testing.assert_array_equal(figures(sim), reference)
    np.testing.assert_array_equal(figures(sim.clone()), reference)
    np.testing.assert_array_equal(figures(sim.get_branch("b")), reference)
    sim.reset_calculations()
    np.testing.assert_array_equal(figures(sim), reference)
    off = figures(sim.baseline)
    np.testing.assert_array_equal(off, figures(Simulation(situation=one_family_for_each_reform())))
    assert (off != reference).any()


def test_two_classes_one_after_the_other():
    parts = tuple(switch_reform("class", "one-year", (p,)) for p in (SCP, HOUSEHOLD_HICBC, NEUTRAL, EXPAND))
    situation = one_family_for_each_reform()
    one = Simulation(situation=copy.deepcopy(situation), reform=parts)
    two = Simulation(situation=copy.deepcopy(situation), reform=parts[::-1])
    ref = Simulation(situation=situation, reform=switch_reform("dict", "one-year"))
    for y in SPAN_YEARS:
        for v in ("CB_HITC", "income_tax", "net_income", "scottish_child_payment", "household_net_income"):
            np.testing.assert_array_equal(money(one, v, y), money(ref, v, y))
            np.testing.assert_array_equal(money(two, v, y), money(ref, v, y))


def test_switched_on_then_off():
    on = set_parameter(SCP, True, period="year:2027:1")
    off = set_parameter(SCP, False, period="year:2027:1")
    sim = Simulation(situation=scp_family(2027), reform=(on, off))
    base = Simulation(situation=scp_family(2027))
    equals(money(sim, "scottish_child_payment", 2027), money(base, "scottish_child_payment", 2027))
