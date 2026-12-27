"""Throwaway table: made-up couples on main, the bundle and the repair."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from zz_side_lib import ROOT, main_tree, run

WORKER = r'''
import json, sys
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
assert policyengine_uk.__file__.startswith(sys.argv[3]), policyengine_uk.__file__
out = []
for year, a, b, unit, region in json.load(open(sys.argv[1])):
    y = lambda d: {k: {year: v} for k, v in d.items()}
    sim = Simulation(situation={"people": {"a": y(a), "b": y(b)}, "benunits": {"u": {"members": ["a", "b"], **y(unit)}}, "households": {"h": {"members": ["a", "b"], "region": {year: region}}}})
    g = lambda v: np.asarray(sim.calculate(v, year), dtype=float).round(2).tolist()
    out.append([g("housing_benefit"), g("is_on_income_related_esa"), g("esa_includes_support_component"), g("esa_income"), g("esa_income_claimant_remunerative_work"), g("is_on_income_based_jsa")])
json.dump(out, open(sys.argv[2], "w"))
'''
S, X = "esa_includes_support_component", "esa_income_claimant_remunerative_work"
def test_table():
    base = dict(would_claim_uc=False, housing_benefit_pre_benefit_cap=19000, would_claim_housing_benefit=True)
    E = {**base, "esa_income": 4800}
    A, B = dict(age=45), dict(age=42)
    W = dict(weekly_hours=20, employment_income=9360)   # 180 a week: within 16 x the minimum wage, 20 hours
    W10 = dict(weekly_hours=20, employment_income=10400)
    R = dict(esa_income_reported=4800)
    C = dict(esa_contrib=2600)
    rows = [
        ("supervised-size work, A true B false, entered", {**A, **W, S: True}, {**B, S: False}, E),
        ("same, A's work entered as exempt", {**A, **W, S: True, X: False}, {**B, S: False}, E),
        ("same, both exempt flags entered", {**A, **W, S: True, X: False}, {**B, S: False, X: False}, E),
        ("same, unstated component", {**A, **W}, B, E),
        ("same, A reports, not entered, exempt", {**A, **W, **R, S: True, X: False}, {**B, S: False}, base),
        ("same, A reports, not exempt", {**A, **W, **R, S: True}, {**B, S: False}, base),
        ("both report, A exempt", {**A, **W, "esa_income_reported": 3600, S: True, X: False}, {**B, "esa_income_reported": 1200, S: False}, base),
        ("both report, A not exempt", {**A, **W, "esa_income_reported": 3600, S: True}, {**B, "esa_income_reported": 1200, S: False}, base),
        ("A 15h 100/wk true, B false, entered", {**A, "weekly_hours": 15, "employment_income": 5200, S: True}, {**B, S: False}, E),
        ("A reports and works, entered too, true/false", {**A, **W10, **R, S: True}, {**B, S: False}, E),
        ("A false, B contrib true, entered", {**A, S: False}, {**B, **C, S: True}, E),
        ("A true, B contrib false, B reports", {**A, S: True}, {**B, **C, **R, S: False}, base),
        ("A works 20, true; B contrib false, entered", {**A, **W10, S: True}, {**B, **C, S: False}, E),
        ("B carer 30h low pay; A true, B false, entered", {**A, S: True}, {**B, "weekly_hours": 30, "employment_income": 900, S: False}, E),
        ("A 69 true (old award), B 54 false, entered", {"age": 69, S: True}, {"age": 54, S: False}, E),
        ("69+54 unstated, JSA entered", {"age": 69}, {"age": 54}, {**base, "jsa_income": 4800}),
    ]
    jobs, names = [], []
    for year in (2016, 2025):
        for n, a, b, u in rows: names.append((year, n)); jobs.append([year, a, b, u, "NORTH_EAST"])
    AFTER = "00ae7a88ef86a099b5488f34fc2e1776a07a1969"
    got = [run(t, WORKER, jobs) for t in (main_tree(), main_tree(AFTER), ROOT)]
    lines = []
    for i, (y, n) in enumerate(names):
        m, b, r = (g[i] for g in got)
        lines.append(f"{y} {n}: HB {m[0]} | {b[0]} | {r[0]} on {m[1]} {b[1]} {r[1]} comp {m[2]} {b[2]} {r[2]} esa {r[3]} barred {r[4]} jsa {m[5]} {r[5]}")
    raise AssertionError("\n" + "\n".join(lines))
