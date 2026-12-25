"""Throwaway."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest
from policyengine_core.model_api import YEAR
from policyengine_core.variables import Variable as CoreVariable

from policyengine_uk.utils.dependencies import (
    calculate_dependency_contributions,
    calculate_with_dependency_zeroed,
)
from policyengine_uk.utils.supplied_inputs import is_supplied_input, set_model_value

spec = importlib.util.spec_from_file_location(
    "zz_tdc", Path(__file__).with_name("test_dependency_contributions.py")
)
t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)


def var(name, formula):
    return type(
        name,
        (CoreVariable,),
        dict(
            label=name,
            value_type=float,
            entity=t.CORE_PERSON,
            definition_period=YEAR,
            formula=formula,
        ),
    )


def show(sim, name, *deps):
    out = {}
    for dep in deps:
        try:
            out[dep] = float(calculate_with_dependency_zeroed(sim, name, dep, 2026)[0])
        except Exception as e:
            out[dep] = f"{type(e).__name__}: {str(e)[:160]}"
    try:
        out["all"] = calculate_dependency_contributions(sim, name, 2026).to_dict()
    except Exception as e:
        out["all"] = f"{type(e).__name__}: {str(e)[:160]}"
    return out


def a_twice(person, period):
    leaf = person("core_leaf", period)
    aside = person.simulation.get_branch("aside")
    first = aside.calculate("core_kept", period)
    aside.set_input("core_kept", period, [15.0])
    second = aside.calculate("core_kept", period)
    return np.where(leaf > 0, leaf + second, first)


def a_own(person, period):
    leaf = person("core_leaf", period)
    first = person("core_kept", period)
    person.simulation.set_input("core_kept", period, [15.0])
    second = person("core_kept", period)
    return np.where(leaf > 0, leaf + second, first)


def b_remade(person, period):
    leaf = person("core_leaf", period)
    sim = person.simulation
    values = []
    for amount in [7.0, 15.0]:
        aside = sim.get_branch("aside")
        aside.set_input("core_input", period, [amount])
        values.append(aside.calculate("core_double_input", period))
        del sim.branches["aside"]
    return np.where(leaf > 0, leaf + values[1], values[0])


def double_input(person, period):
    return 2 * person("core_input", period)


def c_sets_then_reads(person, period):
    leaf = person("core_leaf", period)
    if leaf.any():
        return leaf
    person.simulation.set_input("core_input", period, [25.0])
    return person("core_double_input", period)


def d_stale(person, period):
    sim = person.simulation
    leaf = person("core_leaf", period)
    aside = sim.get_branch("aside")
    aside.set_input("core_kept", period, [10.0])
    kept = aside.calculate("core_kept", period)
    supplied = is_supplied_input(aside.populations["person"], "core_kept", period, kept)
    del sim.branches["aside"]
    return leaf + kept + 100 * supplied * (leaf == 0)


def d_holder(person, period):
    sim = person.simulation
    leaf = person("core_leaf", period)
    aside = sim.get_branch("aside")
    aside.get_holder("core_kept")._set(period, np.array([10.0]), "aside", is_input=True)
    kept = aside.calculate("core_kept", period)
    stored = t.reads_nonderived_value(aside.get_holder("core_kept"), period, "aside")
    del sim.branches["aside"]
    return leaf + kept + 100 * stored * (leaf == 0)


def g_fallback_status(person, period):
    leaf = person("core_leaf", period)
    if leaf.any():
        return leaf
    last = person("core_input", period.last_year)
    return last + 100 * is_supplied_input(person, "core_input", period.last_year, last)


def test_a():
    lines = []
    for name, f in [("a_twice", a_twice), ("a_own", a_own)]:
        sim = t.core_toy_simulation(t.core_leaf, t.core_kept, var(name, f))
        first = sim.calculate(name, 2026)
        lines.append(f"PROBE {name} first {first} want zero-leaf 10: {show(sim, name, 'core_leaf')}")
    sim = t.core_toy_simulation(
        t.core_leaf, t.core_input, var("core_double_input", double_input), var("b_remade", b_remade)
    )
    lines.append(f"PROBE b first {sim.calculate('b_remade', 2026)} want 14: {show(sim, 'b_remade', 'core_leaf')}")
    sim = t.core_toy_simulation(
        t.core_leaf, t.core_input, var("core_double_input", double_input), var("c_sets", c_sets_then_reads)
    )
    lines.append(f"PROBE c first {sim.calculate('c_sets', 2026)} want 50: {show(sim, 'c_sets', 'core_leaf')}")
    for name, f in [("d_stale", d_stale), ("d_holder", d_holder)]:
        for kept_first in [False, True]:
            sim = t.core_toy_simulation(t.core_leaf, t.core_kept, var(name, f))
            if kept_first:
                sim.calculate("core_kept", 2026)
            lines.append(f"PROBE {name} {kept_first} first {sim.calculate(name, 2026)} want 110: {show(sim, name, 'core_leaf')}")
    for last in ["supplied", "model", "default"]:
        sim = t.core_toy_simulation(t.core_leaf, t.core_input, var("g_status", g_fallback_status))
        if last == "supplied":
            sim.set_input("core_input", 2025, [4.0])
        elif last == "model":
            set_model_value(sim, "core_input", 2025, [4.0])
        lines.append(f"PROBE g {last} first {sim.calculate('g_status', 2026)} want 104/4/10: {show(sim, 'g_status', 'core_leaf')}")
    pytest.fail("\n".join(lines), pytrace=False)


def uk(f, situation, name, *vars_, reform=None):
    class R(t.Reform):
        def apply(self):
            for v in vars_:
                self.add_variable(v)

    return t.Simulation(situation=situation, reform=R, trace=True)


def test_uk_people():
    # Two people in one simulation, and earnings uprated from last year.
    def f(person, period, parameters):
        now = person("employment_income", period)
        last = person("employment_income", period.last_year)
        return np.where(now > 0, now, last / 2)

    class toy_back(t.Variable):
        label = "x"
        value_type = float
        entity = t.Person
        definition_period = YEAR
        formula = f

    def g(person, period, parameters):
        now = person("employment_income", period)
        return now if now.any() else person("employment_income", period.last_year)

    class toy_lazy(t.Variable):
        label = "x"
        value_type = float
        entity = t.Person
        definition_period = YEAR
        formula = g

    sim = uk(None, t.make_situation(2025, [(40, 10_000.0, 0.0), (30, 0.0, 0.0)], []), "toy_back", toy_back, toy_lazy)
    lines = []
    for name in ["toy_back", "toy_lazy"]:
        lines.append(f"PROBE uk {name} {sim.calculate(name, 2026)}")
        try:
            lines.append(str(calculate_with_dependency_zeroed(sim, name, "employment_income", 2026)))
            lines.append(str(calculate_dependency_contributions(sim, name, 2026).to_dict()))
        except Exception as e:
            lines.append(repr(e)[:300])
    pytest.fail("\n".join(lines), pytrace=False)


def test_removed():
    def twice(person, period):
        leaf = person("core_leaf", period)
        aside = person.simulation.get_branch("aside")
        first = aside.calculate("core_kept", period)
        aside.set_input("core_kept", period, [15.0])
        second = aside.calculate("core_kept", period)
        del person.simulation.branches["aside"]
        return np.where(leaf > 0, leaf + second, first)

    lines = []
    for name, f in [("twice_removed", twice), ("a_twice", a_twice), ("a_own", a_own)]:
        sim = t.core_toy_simulation(t.core_leaf, t.core_kept, var(name, f))
        first = sim.calculate(name, 2026)
        got = show(sim, name, "core_leaf")
        fresh = t.core_toy_simulation(t.core_leaf, t.core_kept, var(name, f))
        fresh.set_input("core_leaf", 2026, [0.0])
        lines.append(f"PROBE {name} first {first} truth at zero {fresh.calculate(name, 2026)}: {got}")
    pytest.fail("\n".join(lines), pytrace=False)
