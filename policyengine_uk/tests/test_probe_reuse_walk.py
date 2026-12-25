"""Throwaway: what a reused baseline shares, by the garbage collector's view. Not for the pull request."""

import copy
import gc
import shutil
import time
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from policyengine_core.entities import Entity, Role
from policyengine_core.enums import Enum
from policyengine_core.parameters import Parameter

import policyengine_uk
from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.tests.test_prepared_baseline import (
    LOWER_ALLOWANCE,
    PERSONAL_ALLOWANCE,
    ScaledMicrosimulation,
    local_data,
    mutable_parts,
)
from policyengine_uk.tests.test_probe_reuse_names import NAMES, different
from policyengine_uk.utils import prepared_baseline as helper

FAMILIES = [(30_000, True), (18_000, True), (0, True), (125_000, False)]
STOP = (
    type, types.FunctionType, types.BuiltinFunctionType, types.ModuleType,
    types.CodeType, types.MappingProxyType, types.GetSetDescriptorType,
    types.MemberDescriptorType, types.WrapperDescriptorType, property,
    str, bytes, int, float, bool, type(None), np.dtype, np.generic, Enum,
    Entity, Role,
)


def reach(root):
    seen, pending, how = {}, [root], {}
    while pending:
        item = pending.pop()
        if isinstance(item, STOP) or id(item) in seen:
            continue
        seen[id(item)] = item
        for inner in gc.get_referents(item):
            if id(inner) not in seen and id(inner) not in how:
                how[id(inner)] = item
            pending.append(inner)
        if isinstance(item, np.ndarray) and item.base is not None:
            pending.append(item.base)
    return seen, how


def chain(how, key, limit=6):
    names = []
    while key in how and len(names) < limit:
        item = how[key]
        names.append(type(item).__name__)
        key = id(item)
    return " < ".join(names)


def shared(first, second):
    (a, how), (b, _) = reach(first), reach(second)
    out = {}
    for key in a.keys() & b.keys():
        item = a[key]
        if isinstance(item, (tuple, frozenset, slice, range)):
            continue
        out.setdefault(type(item).__name__, []).append(
            f"{repr(item)[:80]} IN {chain(how, key)}"
        )
    return {name: (len(items), items[:3]) for name, items in out.items()}, len(b)


def test_figures(tmp_path, monkeypatch):
    lines = []
    path = local_data(tmp_path / "w.h5", families=FAMILIES, gains=True)
    start = time.perf_counter()
    prepared = Microsimulation.prepare_baseline(dataset=path)
    lines.append(("prepare seconds", round(time.perf_counter() - start, 2)))
    for token in (None, prepared, None, prepared):
        start = time.perf_counter()
        one = Microsimulation(
            dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=token
        )
        lines.append((f"seconds reuse={token is not None}", round(time.perf_counter() - start, 2)))
    ordinary = Microsimulation(dataset=path, scenario=LOWER_ALLOWANCE)
    source = prepared._simulation
    for name, other in (
        ("consumer baseline", one.baseline),
        ("consumer", one),
        ("ordinary simulation", ordinary),
    ):
        found, size = shared(source, other)
        lines.append((f"shared with the {name} ({size} objects)", found))
    lists = sum(
        any(isinstance(p.value, list) for p in node.values_list)
        for node in source.tax_benefit_system.parameters.get_descendants()
        if isinstance(node, Parameter)
    )
    lines.append(("parameters with a list value", lists))
    # The trace.
    tokens = Simulation.prepare_baseline(dataset=path, trace=True)
    for token in (None, tokens):
        sim = Simulation(
            dataset=path, scenario=LOWER_ALLOWANCE, trace=True, prepared_baseline=token
        )
        lines.append((f"trees, reuse={token is not None}", len(sim.baseline.tracer.trees)))
        sim.baseline.calculate("income_tax", 2026)
        lines.append(("trees after one more", len(sim.baseline.tracer.trees)))
    # Weighted options, in figures.
    data = local_data(tmp_path / "o.h5", weights=[1_000.0, 500.0])
    token = ScaledMicrosimulation.prepare_baseline(dataset=data)
    for given, scale in ((None, 2), (token, None), (token, 2)):
        try:
            sim = ScaledMicrosimulation(
                dataset=data, scenario=LOWER_ALLOWANCE, prepared_baseline=given,
                baseline_scale=scale,
            )
            total = float(sim.baseline.calculate("employment_income", 2026).sum())
        except ValueError as error:
            total = str(error)
        lines.append((f"options token={given is not None} scale={scale}", total))
    # Leftover files in the real packages.
    root = tmp_path / "package"
    shutil.copytree(Path(policyengine_uk.__file__).parent, root)
    find = helper.util.find_spec
    here = types.SimpleNamespace(origin=str(root / "__init__.py"))
    start = time.perf_counter()
    lines.append(("copy has the same digest", None))
    real = helper._package_fingerprint("policyengine_uk")
    monkeypatch.setattr(helper.util, "find_spec", lambda name: here)
    lines[-1] = (lines[-1][0], helper._package_fingerprint("policyengine_uk") == real)
    first = helper._package_fingerprint("policyengine_uk")
    lines.append(("fingerprint seconds", round(time.perf_counter() - start, 2)))
    left = root / "parameters" / ".DS_Store"
    left.write_text("x")
    lines.append(("same with .DS_Store", helper._package_fingerprint("policyengine_uk") == first))
    left.unlink()
    left = root / "parameters" / "extra.yaml"
    left.write_text("")
    lines.append(("same with a new yaml", helper._package_fingerprint("policyengine_uk") == first))
    left.unlink()
    monkeypatch.setattr(helper.util, "find_spec", find)
    # newissue.md: a list emptied in one ordinary simulation reaches the next one.
    adult = {
        "people": {"adult": {"age": {2026: 40}, "employment_income": {2026: 30_000}}},
        "benunits": {"b": {"members": ["adult"]}},
        "households": {"h": {"members": ["adult"]}},
    }
    sim = Simulation(situation=adult)
    lines.append(("income tax", float(sim.calculate("income_tax", 2026)[0])))
    node = sim.tax_benefit_system.parameters.get_child(
        "gov.hmrc.income_tax.step_5_tax_components"
    )
    points = [point.value for point in node.values_list]
    keep = copy.deepcopy(points)
    fresh_token = Simulation.prepare_baseline(dataset=data)
    for value in points:
        value.clear()
    lines.append(
        ("income tax later", float(Simulation(situation=adult).calculate("income_tax", 2026)[0]))
    )
    sim = Simulation(dataset=data, scenario=LOWER_ALLOWANCE, prepared_baseline=fresh_token)
    lines.append(("prepared baseline then", sim.baseline.calculate("income_tax", 2026).tolist()))
    for value, old in zip(points, keep):
        value.extend(old)
    pytest.fail("\n".join(f"@> {name}: {value}" for name, value in lines))


@pytest.mark.parametrize(
    "changes",
    [
        {
            "gov.simulation.labour_supply_responses.income_elasticity": -0.1,
            "gov.simulation.labour_supply_responses.substitution_elasticity": 0.2,
        },
        {"gov.simulation.capital_gains_responses.elasticity": -0.5},
        {"gov.contrib.policyengine.disable_simulated_benefits": True},
        {"gov.contrib.policyengine.budget.nhs": 10},
        {"gov.abolitions.child_benefit": True},
    ],
    ids=["labour", "gains", "disable", "budget", "abolish"],
)
def test_reforms_that_read_the_baseline(tmp_path, changes):
    path = local_data(tmp_path / "r.h5", families=FAMILIES, gains=True)
    prepared = Microsimulation.prepare_baseline(dataset=path)
    both = {**changes, PERSONAL_ALLOWANCE: {"2026": 10_000}}
    one, other = (
        Microsimulation(
            dataset=path, scenario=Scenario(parameter_changes=both), prepared_baseline=token
        )
        for token in (None, prepared)
    )
    for year in (2025, 2026, 2027):
        assert not different(one, other, year, NAMES)[0]
        assert not different(one.baseline, other.baseline, year, NAMES)[0]
        assert not different(one.baseline.baseline, other.baseline.baseline, year, NAMES)[0]


@pytest.mark.parametrize(
    "step",
    ["_own_containers", "_own_variable", "_own_parameter_contents", "_own_system"],
)
def test_the_walk_catches_a_missing_step(tmp_path, monkeypatch, step):
    path = local_data(tmp_path / "m.h5", gains=True)
    prepared = Simulation.prepare_baseline(dataset=path)
    monkeypatch.setattr(helper, step, lambda *args: None)
    consumer = Simulation(
        dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared
    )
    a, _keep = mutable_parts(prepared._simulation)
    b, _more = mutable_parts(consumer.baseline)
    assert a.keys() & b.keys()
