"""Throwaway checks for a review: not for merging."""

import base64
import copy
import time
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import *
from zz_homes import ALL, KEYS, SPANS, SW, gaps, homes, reform_of, table
from policyengine_uk.utils.scenario import Scenario

Y = [2025, 2026, 2027, 2028, 2029]
K = KEYS


def pack(tag, lines):
    packed = base64.b64encode(zlib.compress("\n".join(x[:3000] for x in lines).encode(), 9)).decode()
    pytest.fail("\n".join(f"Z{tag:02d}{k:02d}:" + packed[380 * k : 380 * k + 380] for k in range(len(packed) // 380 + 1)), pytrace=False)


def part(t, years, inside=True):
    return {k: v for k, v in t.items() if (k[1] in years) == inside}


@pytest.mark.parametrize("names", [("HICBC", "SCP"), ("MA", "HICBC+IT"), ("IT", "MA+IT"), ("MA+IT+HICBC+SCP",)])
def test_objects(names):
    """Clones, branches, baselines and saved inputs of a dated reform."""
    situation, _ = homes(9001, 40, Y, "plain")
    lines = []
    law = table(Simulation(situation=situation), K, Y)
    for name in names:
        on = {2027, 2028}
        full = table(Simulation(situation=situation, reform=reform_of(name, ALL)), K, Y)
        make = lambda: Simulation(situation=situation, reform=reform_of(name, SPANS["mid"][0]))

        def check(label, t):
            a, b = gaps(part(law, on, False), part(t, on, False)), gaps(part(full, on), part(t, on))
            lines.append(f"{name} {label}: outside {len(a)} {a[:3]} inside {len(b)} {b[:3]}")

        sim = make()
        check("clone before", table(sim.clone(), K, Y[::-1]))
        check("branch before", table(sim.get_branch("x"), K, Y))
        check("branch own system", table(sim.get_branch("y", clone_system=True), K, Y))
        t = table(sim, K, Y)
        check("itself after branches", t)
        lines.append(f"{name} baseline: {len(gaps(law, table(sim.baseline, K, Y)))}; changed inside {len(gaps(part(law, on), part(t, on)))}")
        check("clone after", table(sim.clone(), K, Y))
        frame = sim.to_input_dataframe()
        plain = Simulation(situation=situation).to_input_dataframe()
        lines.append(f"{name} saved inputs equal those without reform: {frame.equals(plain)} {frame.shape} {plain.shape}")
        if name in ("MA+IT+HICBC+SCP", "SCP"):
            back = table(Simulation(dataset=frame), K, Y)
            lines.append(f"{name} saved, loaded without reform: {len(gaps(table(Simulation(dataset=plain), K, Y), back))}")
            check("saved, loaded with reform", table(Simulation(dataset=frame, reform=reform_of(name, SPANS["mid"][0])), K, Y))
    pack({"HICBC": 11, "MA": 12, "IT": 13}.get(names[0], 14), lines)


def test_two():
    """Two reforms with different years; later parameter edits; both orders."""
    situation, _ = homes(9002, 40, Y, "plain")
    lines = []
    law = table(Simulation(situation=situation), K, Y)
    one = {}
    for name in ("HICBC", "MA", "IT", "SCP", "MA+IT", "HICBC+IT", "HICBC+MA", "HICBC+SCP"):
        one[name] = table(Simulation(situation=situation, reform=reform_of(name, ALL)), K, Y)
    for a, b in (("MA", "IT"), ("HICBC", "IT"), ("HICBC", "MA"), ("HICBC", "SCP")):
        for flip in (False, True):
            first, second = {k: v for k, v in reform_of(a, ["2026"]).items()}, reform_of(b, ["2026", "2028"])
            first = {p: {"2026": v["2026"], "2027": v["2026"]} for p, v in first.items()}
            changes = {**second, **first} if flip else {**first, **second}
            t = table(Simulation(situation=situation, reform=changes), K, Y)
            joined = f"{a}+{b}" if f"{a}+{b}" in one else f"{b}+{a}"
            want = {2025: law, 2026: one[joined], 2027: one[a], 2028: one[b], 2029: law}
            for y in Y:
                g = gaps(part(want[y], {y}), part(t, {y}))
                if g:
                    lines.append(f"{a} {b} flip {flip} {y}: {len(g)} {g[:5]}")
            lines.append(f"{a} {b} flip {flip} done")
    # Change after the simulation is built; a reform class; a scenario function; an incomplete switch-off.
    path = "gov.contrib.scotland.scottish_child_payment.in_effect"

    def fn(sim):
        sim.tax_benefit_system.parameters.get_child(path).update(period="year:2027:2", value=True)

    late = Scenario(simulation_modifier=fn)
    early = Scenario(simulation_modifier=fn, applied_before_data_load=True)
    off = Scenario.from_reform({path: {"2026": True, "2027": True, "2028": True}}) + Scenario.from_reform({path: {"2026": False}})
    for label, scenario in (("function", late), ("function before load", early), ("on then off", off)):
        t = table(Simulation(situation=situation, scenario=scenario), K, Y)
        lines.append(f"{label}: outside {len(gaps(part(law, {2027, 2028}, False), part(t, {2027, 2028}, False)))} inside {len(gaps(part(one['SCP'], {2027, 2028}), part(t, {2027, 2028})))}")
    for name in ("HICBC", "MA", "IT", "SCP"):
        try:
            sim = Simulation(situation=situation)
            sim.apply_reform(reform_of(name, ALL))
            t = table(sim, K, Y)
            lines.append(f"{name} applied to a built simulation: from law {len(gaps(law, t))} from reform {len(gaps(one[name], t))}")
        except Exception as error:
            lines.append(f"{name} applied to a built simulation: {type(error).__name__} {str(error)[:200]}")
        sim = Simulation(situation=situation, reform=reform_of(name, ALL))
        sim.apply_reform(reform_of(name, []) or {}) if False else None
        off = {p: {ALL[0]: (0.1 if p.endswith("ma_rate") else False)} for p in SW[name]}
        sim.apply_reform(off)
        t = table(sim, K, Y)
        lines.append(f"{name} switched off on a built simulation: from law {len(gaps(law, t))} from reform {len(gaps(one[name], t))}")
    pack(2, lines)


CB = "gov.contrib.conservatives.cb_hitc_household"
IT = "gov.contrib.cps.marriage_tax_reforms.marriage_neutral_it.neutralise_income_tax"


def test_cases():
    """Hand homes for whose income counts, one simulation for each home."""
    lines = []

    def adult(age, pay, **more):
        return {"age": {2026: age}, "employment_income": {2026: pay}, **{k: {2026: v} for k, v in more.items()}}

    kid = lambda age, **more: {"age": {2026: age}, **{k: {2026: v} for k, v in more.items()}}
    flag = dict(is_parent=True)
    cases = {
        "38/36 45k+45k child 4": ({"a": adult(38, 45000), "b": adult(36, 45000), "c": kid(4)}, {}),
        "50/27 45k+45k child 1": ({"a": adult(50, 45000), "b": adult(27, 45000), "c": kid(1)}, {}),
        "50/27 45k+45k child 1, is_married": ({"a": adult(50, 45000), "b": adult(27, 45000), "c": kid(1)}, {"is_married": True}),
        "50/27 45k+45k child 1, both MARRIED": ({"a": adult(50, 45000, marital_status="MARRIED"), "b": adult(27, 45000, marital_status="MARRIED"), "c": kid(1)}, {"is_married": True}),
        "50/27 45k+45k child 1, both is_parent": ({"a": adult(50, 45000, **flag), "b": adult(27, 45000, **flag), "c": kid(1)}, {}),
        "50/27 45k+45k child 1, roles": ({"a": adult(50, 45000, is_claimant_or_partner=True), "b": adult(27, 45000, is_claimant_or_partner=True), "c": kid(1, is_claimant_or_partner=False)}, {}),
        "50/27 70k+30k child 1": ({"a": adult(50, 70000), "b": adult(27, 30000), "c": kid(1)}, {}),
        "50/27 30k+70k child 1": ({"a": adult(50, 30000), "b": adult(27, 70000), "c": kid(1)}, {}),
        "50/27 30k+90k child 1": ({"a": adult(50, 30000), "b": adult(27, 90000), "c": kid(1)}, {}),
        "50/27 0+90k child 1, both MARRIED": ({"a": adult(50, 0, marital_status="MARRIED"), "b": adult(27, 90000, marital_status="MARRIED"), "c": kid(1)}, {"is_married": True}),
        "17/17 couple child 0, 65k+0": ({"a": adult(17, 65000, is_parent=True), "b": adult(17, 0, is_parent=True), "c": kid(0)}, {}),
        "lone 45 55k, student 18 12k": ({"a": adult(45, 55000), "c": kid(18, employment_income=12000, current_education="UPPER_SECONDARY")}, {}),
        "lone 45 55k, grown son 25 30k, child 8": ({"a": adult(45, 55000), "b": adult(25, 30000), "c": kid(8)}, {}),
        "35k+35k child with 45k interest": ({"a": adult(40, 35000), "b": adult(39, 35000), "c": kid(11, savings_interest_income=45000)}, {}),
        "20k+20k child with 45k interest": ({"a": adult(40, 20000), "b": adult(39, 20000), "c": kid(11, savings_interest_income=45000)}, {}),
        "three adults 40/38/36 30k each child 4": ({"a": adult(40, 30000), "b": adult(38, 30000), "d": adult(36, 30000), "c": kid(4)}, {}),
        "grandparent head 60 40k, daughter 30 parent 40k, child 3": ({"a": adult(60, 40000), "b": adult(30, 40000, is_parent=True), "c": kid(3)}, {}),
        "one adult only": ({"a": adult(40, 70000), "c": kid(3)}, {}),
    }
    for label, (people, unit) in cases.items():
        situation = {"people": people, "benunits": {"u": {"members": list(people), "would_claim_child_benefit": {2026: True}, "child_benefit_opts_out": {2026: False}, **{k: {2026: v} for k, v in unit.items()}}}, "households": {"h": {"members": list(people)}}}
        row = []
        for path in (CB, IT):
            try:
                sim = Simulation(situation=copy.deepcopy(situation), reform={path: {"2015-01-01.2045-12-31": True}})
                row.append(" ".join(f"{v}={[round(float(x), 2) for x in sim.calculate(v, 2026)]}" for v in (("child_benefit", "CB_HITC") if path == CB else ("income_tax", "net_income"))))
            except Exception as error:
                row.append(f"{type(error).__name__} {str(error)[:100]}")
        lines.append(f"{label}: " + " | ".join(row))
    # A big benefit unit with nobody an adult, and a baby in the first Scottish years.
    for year in (2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2028):
        for amount in (None, 15):
            changes = {"gov.contrib.scotland.scottish_child_payment.in_effect": {"2015-01-01.2045-12-31": True}}
            if amount:
                changes["gov.contrib.scotland.scottish_child_payment.under_one"] = {"2015-01-01.2045-12-31": amount}
            people = {"a": {"age": {year: 30}}, "b": {"age": {year: 0}, "would_claim_scp": {year: True}}, "c": {"age": {year: 3}, "would_claim_scp": {year: True}}}
            situation = {"people": people, "benunits": {"u": {"members": list(people), "universal_credit": {year: 5000}}}, "households": {"h": {"members": list(people), "region": {year: "SCOTLAND"}}}}
            a = Simulation(situation=copy.deepcopy(situation), reform=changes).calculate("scottish_child_payment", year)
            b = Simulation(situation=copy.deepcopy(situation)).calculate("scottish_child_payment", year)
            lines.append(f"SCP {year} under_one {amount}: reform {a.round(2).tolist()} law {b.round(2).tolist()}")
    pack(3, lines)


def test_time():
    """How long an ordinary home takes to build and to calculate."""
    lines = []
    situation, _ = homes(9003, 1, [2026], "plain")
    for label, reform in (("no reform", None), ("rate reform", {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 0.21}})):
        build, calc = [], []
        for _ in range(7):
            t = time.perf_counter()
            sim = Simulation(situation=copy.deepcopy(situation), reform=reform)
            build.append(time.perf_counter() - t)
            t = time.perf_counter()
            sim.calculate("household_net_income", 2026)
            calc.append(time.perf_counter() - t)
        lines.append(f"{label}: build {sorted(build)[3]:.3f} least {min(build):.3f} calc {sorted(calc)[3]:.3f} least {min(calc):.3f}")
        t = time.perf_counter()
        for _ in range(20000):
            sim.calculate("household_net_income", 2026)
        lines.append(f"{label}: cached read {(time.perf_counter() - t) / 20000 * 1e6:.1f} microseconds")
    pack(4, lines)
