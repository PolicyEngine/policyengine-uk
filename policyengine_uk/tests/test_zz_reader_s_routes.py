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


class Late(Exception):
    pass


def guard(lines, began, limit=780):
    """Print what there is before the run's time is up."""
    if time.time() - began > limit:
        lines.append("OUT OF TIME HERE")
        raise Late


def part(t, years, inside=True):
    return {k: v for k, v in t.items() if (k[1] in years) == inside}


@pytest.mark.parametrize("names", [("HICBC", "SCP"), ("MA+IT+HICBC+SCP",), ("MA",), ("IT",)])
def test_objects(names):
    """Clones, branches, baselines and saved inputs of a dated reform."""
    began, lines = time.time(), []
    try:
        objects(names, lines, began)
    except Late:
        pass
    lines.append(f"seconds {time.time() - began:.0f}")
    pack({"HICBC": 11, "MA": 12, "IT": 13}.get(names[0], 14), lines)


def objects(names, lines, began):
    Y = [2026, 2027, 2028]
    situation, _ = homes(9001, 14, Y, "plain")
    law = table(Simulation(situation=situation), K, Y)
    for name in names:
        on = {2027}
        full = table(Simulation(situation=situation, reform=reform_of(name, ALL)), K, [2027])
        make = lambda: Simulation(situation=situation, reform=reform_of(name, ["2027"]))

        def check(label, t):
            a, b = gaps(part(law, on, False), part(t, on, False)), gaps(part(full, on), part(t, on))
            lines.append(f"{name} {label}: outside {len(a)}/{len(part(t, on, False))} {a[:3]} inside {len(b)}/{len(part(t, on))} {b[:3]} at {time.time() - began:.0f}")
            guard(lines, began)

        sim = make()
        t = table(sim, K, Y)
        check("itself", t)
        lines.append(f"{name} baseline: {len(gaps(law, table(sim.baseline, K, Y)))}; changed inside {len(gaps(part(law, on), part(t, on)))}")
        frame = sim.to_input_dataframe()
        plain = Simulation(situation=situation).to_input_dataframe()
        lines.append(f"{name} saved inputs equal those without reform: {frame.equals(plain)} {frame.shape} {plain.shape}")
        check("clone after", table(sim.clone(), K, Y))
        sim = make()
        check("clone before", table(sim.clone(), K, Y[::-1]))
        check("branch before", table(sim.get_branch("x"), K, Y))
        check("branch own system", table(sim.get_branch("y", clone_system=True), K, Y))
        try:
            loaded = Simulation(dataset=plain)
            lines.append(f"{name} loaded without reform differs from the entered homes in {len(gaps(law, table(loaded, K, Y)))}")
            back = table(Simulation(dataset=frame, reform=reform_of(name, ["2027"])), K, Y)
            base = table(Simulation(dataset=plain), K, Y)
            always = table(Simulation(dataset=plain, reform=reform_of(name, ALL)), K, Y)
            lines.append(f"{name} saved, loaded with reform: outside {len(gaps(part(base, on, False), part(back, on, False)))} inside {len(gaps(part(always, on), part(back, on)))} changed {len(gaps(part(base, on), part(back, on)))}")
        except Exception as error:
            lines.append(f"{name} saved: {type(error).__name__} {str(error)[:300]}")
        guard(lines, began)


@pytest.mark.parametrize("pair", [("HICBC", "SCP"), ("HICBC", "IT"), ("MA", "IT"), ("HICBC", "MA"), ("SAVED", "SAVED")])
def test_two(pair):
    """Two reforms with different years; later parameter edits; both orders."""
    began, lines = time.time(), []
    try:
        two(pair, lines, began)
    except Late:
        pass
    lines.append(f"seconds {time.time() - began:.0f}")
    pack(30 if pair[0] == "SAVED" else 20 + ["SCP", "IT", "MA"].index(pair[1]) + 3 * (pair[0] == "MA"), lines)


def two(pair, lines, began):
    if pair[0] == "SAVED":
        return saved(lines, began)
    a, b = pair
    Y = [2025, 2026, 2027, 2028]
    situation, _ = homes(9002, 14, Y, "plain")
    law = table(Simulation(situation=situation), K, Y)
    one = {name: table(Simulation(situation=situation, reform=reform_of(name, ALL)), K, years) for name, years in ((a, [2027]), (b, [2028]), (f"{a}+{b}", [2026]))}
    for flip in (False, True):
        first = {p: {"2026": v["2026"], "2027": v["2026"]} for p, v in reform_of(a, ["2026"]).items()}
        second = reform_of(b, ["2026", "2028"])
        t = table(Simulation(situation=situation, reform={**second, **first} if flip else {**first, **second}), K, Y)
        want = {2025: law, 2026: one[f"{a}+{b}"], 2027: one[a], 2028: one[b]}
        for y in Y:
            g = gaps(part(want[y], {y}), part(t, {y}))
            lines.append(f"{a} {b} flip {flip} {y}: {len(g)} differ {g[:5]}; from no reform {len(gaps(part(law, {y}), part(t, {y})))}")
        guard(lines, began)
    for name in pair:
        always = table(Simulation(situation=situation, reform=reform_of(name, ALL)), K, Y)
        on = {2027, 2028}

        def fn(sim):
            for p, v in SW[name].items():
                sim.tax_benefit_system.parameters.get_child(p).update(period="year:2027:2", value=v)

        path, value = list(SW[name].items())[0]
        on_off = Scenario.from_reform({path: {"2026": value, "2027": value, "2028": value}}) + Scenario.from_reform({path: {"2026": False}})
        for label, scenario in (("function", Scenario(simulation_modifier=fn)), ("function before load", Scenario(simulation_modifier=fn, applied_before_data_load=True)), ("on then off in 2026", on_off)):
            try:
                t = table(Simulation(situation=situation, scenario=scenario), K, Y)
                lines.append(f"{name} {label}: outside {len(gaps(part(law, on, False), part(t, on, False)))} inside {len(gaps(part(always, on), part(t, on)))}")
            except Exception as error:
                lines.append(f"{name} {label}: {type(error).__name__} {str(error)[:200]}")
            guard(lines, began)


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


def test_more():
    """Couples far apart in age, with no reform, the charge for one year, and the split."""
    lines = []
    adult = lambda age, pay, **more: {"age": {2026: age}, "employment_income": {2026: pay}, **{k: {2026: v} for k, v in more.items()}}
    M = dict(marital_status="MARRIED")
    pairs = [(e, y, p, q) for e, y in ((50, 27), (47, 27), (46, 27), (38, 19), (40, 19), (55, 34)) for p, q in ((30000, 70000), (45000, 45000), (0, 61000), (70000, 30000), (9000, 100000))]
    for label, extra, unit in (("no entry", {}, {}), ("is_married", {}, {"is_married": True}), ("MARRIED", M, {"is_married": True})):
        people, units, houses = {}, {}, {}
        for i, (elder, younger, p, q) in enumerate(pairs):
            who = {f"a{i}": adult(elder, p, **extra), f"b{i}": adult(younger, q, **extra), f"c{i}": {"age": {2026: 1}, **({"marital_status": {2026: "SINGLE"}} if extra else {})}}
            people.update(who)
            units[f"u{i}"] = {"members": list(who), "would_claim_child_benefit": {2026: True}, "child_benefit_opts_out": {2026: False}, **{k: {2026: v} for k, v in unit.items()}}
            houses[f"h{i}"] = {"members": list(who)}
        situation = {"people": people, "benunits": units, "households": houses}
        out = []
        for reform in (None, {CB: {"2026": True}}):
            sim = Simulation(situation=copy.deepcopy(situation), reform=reform)
            out.append(sim.calculate("CB_HITC", 2026).reshape(-1, 3))
            pairs_by_model = sim.calculate("is_claimant_or_partner", 2026).reshape(-1, 3)
            married = sim.calculate("is_married", 2026)
        for i, (elder, younger, p, q) in enumerate(pairs):
            lines.append(f"{label} {elder}/{younger} {p}+{q}: law {out[0][i].tolist()} reform {out[1][i].tolist()} model couple {pairs_by_model[i].tolist()} married {bool(married[i])}")
    pack(5, lines)


def numbered(sim, years):
    """The loader needs identifiers, which a situation doesn't set."""
    person = sim.persons
    for y in years:
        sim.set_input("person_id", y, np.arange(person.count) + 1)
        for entity in ("benunit", "household"):
            population = sim.populations[entity]
            sim.set_input(f"{entity}_id", y, np.arange(population.count) + 1)
            sim.set_input(f"person_{entity}_id", y, np.asarray(population.members_entity_id) + 1)
    return sim


def saved(lines, began):
    """Save a simulation's homes, load them again and switch a reform on."""
    from policyengine_uk.data import UKSingleYearDataset

    Y = [2025, 2026, 2027]
    for mode in ("plain", "mixed"):
        situation, _ = homes(9005, 16, Y, mode)
        for name in ("HICBC", "HICBC+MA+SCP"):
            on = {2026}
            change = reform_of(name, ["2026"])
            direct = Simulation(situation=situation, reform=change)
            t = table(direct, K, Y)
            for label, make in (("frame", lambda s: s.to_input_dataframe()), ("dataset", lambda s: UKSingleYearDataset.from_simulation(s, 2025))):
                try:
                    data = make(numbered(Simulation(situation=situation), Y))
                    back = table(Simulation(dataset=data, reform=change), K, Y)
                    base = table(Simulation(dataset=data), K, Y)
                    always = table(Simulation(dataset=data, reform=reform_of(name, ALL)), K, Y)
                    a, b = back["CB_HITC", 2026][0], t["CB_HITC", 2026][0]
                    lines.append(f"{mode} {name} {label}: outside {len(gaps(part(base, on, False), part(back, on, False)))} inside {len(gaps(part(always, on), part(back, on)))} changed {len(gaps(part(base, on), part(back, on)))}; from the unsaved in 2026 {[k[0] for k in gaps(part(t, on), part(back, on))][:8]}; charge direct {float(b.sum()):.0f} saved {float(a.sum()):.0f}")
                    # data made from the reformed simulation itself
                    again = make(numbered(Simulation(situation=situation, reform=change), Y))
                    lines.append(f"{mode} {name} {label} saved from the reformed simulation: {len(gaps(back, table(Simulation(dataset=again, reform=change), K, Y)))} differ")
                except Exception as error:
                    lines.append(f"{mode} {name} {label}: {type(error).__name__} {str(error)[:300]}")
                guard(lines, began)


def test_saved_roles():
    """One family enters its roles and another doesn't; the homes are saved and loaded."""
    from policyengine_uk.data import UKSingleYearDataset

    lines = []
    people, units, houses = {}, {}, {}
    for h, enters in ((0, True), (1, False)):
        who = {f"a{h}": {"age": {2025: 40}, "employment_income": {2025: 45000}}, f"b{h}": {"age": {2025: 38}, "employment_income": {2025: 45000}}, f"c{h}": {"age": {2025: 4}}}
        if enters:
            for i, d in enumerate(who.values()):
                d["is_claimant_or_partner"] = {2025: i < 2}
        people.update(who)
        units[f"u{h}"] = {"members": list(who), "would_claim_child_benefit": {2025: True}, "child_benefit_opts_out": {2025: False}}
        houses[f"h{h}"] = {"members": list(who), "region": {2025: "LONDON"}, "council_tax": {2025: 0}, "rent": {2025: 0}, "tenure_type": {2025: "OWNED_OUTRIGHT"}, "household_weight": {2025: 1}}
    situation = {"people": people, "benunits": units, "households": houses}
    for path in (CB, IT):
        reform = {path: {"2025-01-01.2030-12-31": True}}
        v = "CB_HITC" if path == CB else "net_income"
        first = Simulation(situation=copy.deepcopy(situation), reform=reform)
        lines.append(f"{v} direct {first.calculate(v, 2025).tolist()}")
        plain = numbered(Simulation(situation=copy.deepcopy(situation)), [2025])
        reformed = numbered(Simulation(situation=copy.deepcopy(situation), reform=reform), [2025])
        for label, data in (("frame", plain.to_input_dataframe()), ("dataset", UKSingleYearDataset.from_simulation(plain, 2025)), ("dataset of the reformed", UKSingleYearDataset.from_simulation(reformed, 2025))):
            lines.append(f"{v} {label} {Simulation(dataset=data, reform=reform).calculate(v, 2025).tolist()}")
    pack(31, lines)
