"""Throwaway comparison for a review: not for merging."""

import copy
import fcntl
import os
import pickle
import random
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

MAIN = "b4a08f39ed33a6e32836b67cd89cd06ea919328b"
CPS = "gov.contrib.cps.marriage_tax_reforms."
CB = "gov.contrib.conservatives.cb_hitc_household"
IT = CPS + "marriage_neutral_it.neutralise_income_tax"
MA = CPS + "expanded_ma.remove_income_condition"
SCP = "gov.contrib.scotland.scottish_child_payment.in_effect"
ALL = "2015-01-01.2045-12-31"
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_WEST"]
STYLES = ["none", "head", "bothparents", "elderparent", "roles", "elderclaimant", "allfalse", "married", "status", "married+elderparent", "notmarried", "mixed"]
SHAPES = ["near", "gap", "gap", "grown19", "grown25", "threegen", "loneparent", "lonegrown", "teen", "kidincome", "flatgrown"]
PAY = [0, 9000, 20000, 30000, 38000, 45000, 52000, 61000, 70000, 85000, 120000]


def homes(seed, n, years, style):
    r = random.Random(seed)
    P, B, H, info = {}, {}, {}, []
    for h in range(n):
        shape = SHAPES[h % len(SHAPES)]
        how = r.choice(STYLES[:-1]) if style == "mixed" else style
        a = r.randint(24, 58)
        who = []  # tag, age, role, pay
        if shape in ("near", "kidincome", "grown19", "grown25", "threegen", "flatgrown"):
            a = max(a, 46) if shape in ("grown19", "grown25", "flatgrown") else a
            who = [("a", a, 1, r.choice(PAY)), ("b", max(18, a - r.randint(0, 15)), 1, r.choice(PAY))]
        elif shape == "gap":
            a = r.randint(42, 66)
            who = [("a", a, 1, r.choice(PAY)), ("b", a - r.randint(20, min(40, a - 20)), 1, r.choice(PAY))]
        elif shape == "teen":
            who = [("a", r.randint(18, 24), 1, r.choice(PAY[3:])), ("b", 17, 1, r.choice(PAY[:6]))]
        else:
            a = max(a, 47)
            who = [("a", a, 1, r.choice(PAY))]
        if shape == "threegen":
            who.append(("g", a + r.randint(22, 30), 0, r.choice(PAY[:6])))
        if shape == "grown19":
            who.append(("s", 19, 0, r.choice(PAY[:7])))
        if shape in ("grown25", "lonegrown"):
            who.append(("s", 25, 0, r.choice(PAY[:7])))
        for k in range(r.choice([1, 1, 2, 3])):
            who.append((f"k{k}_", r.choice([0, 1, 4, 7, 11, 14]) if shape == "teen" else r.choice([0, 1, 4, 7, 11, 15, 17]) if a > 36 else r.choice([0, 1, 4]), 0, 0))
        if shape == "teen":
            who[-1] = (who[-1][0], 0, 0, 0)
        couple = sum(w[2] for w in who) == 2
        names = []
        for i, (tag, age, role, pay) in enumerate(who):
            d = {"age": age, "employment_income": pay, "would_claim_scp": True}
            if tag[0] == "k" and shape == "kidincome":
                d["savings_interest_income"] = 45000
            if tag == "a" and r.random() < 0.3:
                d["savings_interest_income"] = 3000
            if tag == "b" and r.random() < 0.2:
                d["self_employment_income"] = r.choice([-6000, 8000])
            if how == "head":
                d["is_benunit_head"] = i == 0
            if how == "bothparents":
                d["is_parent"] = bool(role)
            if how in ("elderparent", "married+elderparent"):
                d["is_parent"] = i == 0
            if how == "roles":
                d["is_claimant_or_partner"] = bool(role)
            if how == "elderclaimant" and i == 0:
                d["is_claimant_or_partner"] = True
            if how == "allfalse":
                d["is_claimant_or_partner"] = False
            if how == "status":
                d["marital_status"] = "MARRIED" if role and couple else "SINGLE"
            P[f"{tag}{h}"] = {k: {y: v for y in years} for k, v in d.items()}
            names.append(f"{tag}{h}")
        u = {"would_claim_child_benefit": True, "child_benefit_opts_out": False, "would_claim_uc": r.random() < 0.5, "universal_credit": r.choice([0, 0, 0, 5000])}
        if how in ("married", "status", "married+elderparent"):
            u["is_married"] = couple
        if how == "notmarried":
            u["is_married"] = False
        B[f"u{h}"] = {"members": names, **{k: {y: v for y in years} for k, v in u.items()}}
        members = list(names)
        if shape == "flatgrown":
            P[f"z{h}"] = {"age": {y: 25 for y in years}, "employment_income": {y: 40000 for y in years}}
            B[f"v{h}"] = {"members": [f"z{h}"], "universal_credit": {y: 0 for y in years}}
            members.append(f"z{h}")
        H[f"h{h}"] = {"members": members, "region": {y: REGIONS[h % 5] for y in years}, "rent": {y: 6000 * (h % 2) for y in years}}
        info.append(dict(h=h, shape=shape, how=how, who=who, couple=couple, gap=who[0][1] - who[1][1] if couple else 0))
    return {"people": P, "benunits": B, "households": H}, info


KEYS = """CB_HITC income_tax marriage_allowance net_income adjusted_net_income scottish_child_payment child_benefit
household_net_income universal_credit pension_credit gov_balance winter_fuel_allowance national_insurance""".split()


def table(sim, names, years):
    out = {}
    for y in years:
        for v in names:
            if v not in sim.tax_benefit_system.variables:
                continue
            try:
                out[v, y] = np.asarray(sim.calculate(v, y))
            except Exception as error:
                out[v, y] = np.array([type(error).__name__ + str(error)[:60]])
    return out


def job_draw(style, path):
    from policyengine_uk import Simulation

    years = [2016, 2022, 2026, 2028]
    s, _ = homes(4100 + STYLES.index(style), 55, years, style)
    out = {}
    out["law"] = table(Simulation(situation=copy.deepcopy(s)), KEYS, years)
    out["full"] = table(Simulation(situation=copy.deepcopy(s), reform={path: {ALL: True}}), KEYS, years)
    out["dated"] = table(Simulation(situation=copy.deepcopy(s), reform={path: {"2026": True}}), KEYS, years[::-1])
    return out


def thresholds(y):
    return (50000, 60000) if y < 2024 else (60000, 80000)


def show_draw(style, path, old, new):
    years = [2016, 2022, 2026, 2028]
    s, info = homes(4100 + STYLES.index(style), 55, years, style)
    index = {n: i for i, n in enumerate(s["people"])}
    units = {n: i for i, n in enumerate(s["benunits"])}
    lines = []
    same = lambda a, b: a.shape == b.shape and a.tobytes() == b.tobytes()
    lines.append(f"{style}: no reform differs from main in {sum(not same(old['law'][k], new['law'][k]) for k in new['law'])}/{len(new['law'])}; outside 2026 {sum(not same(new['law'][k], new['dated'][k]) for k in new['law'] if k[1] != 2026)}; inside {sum(not same(new['full'][k], new['dated'][k]) for k in new['law'] if k[1] == 2026)}; errors main {[k for k in old['full'] if old['full'][k].dtype.kind == 'U']} branch {[k for k in new['full'] if new['full'][k].dtype.kind == 'U']}")
    tot = [0, 0, 0, 0.0, 0.0, 0]
    kinds = {}
    nearer, further = set(), set()
    for t in info:
        me = [index[f"{w[0]}{t['h']}"] for w in t["who"]]
        for y in years:
            if path == CB:
                lo, hi = thresholds(y)
                ani = new["full"]["adjusted_net_income", y].astype(float)[me]
                cb = float(new["full"]["child_benefit", y][units[f"u{t['h']}"]])
                joint = sum(round(x, 2) for x, w in zip(ani, t["who"]) if w[2])
                pct = min(100, max(0, int((joint - lo) / (hi - lo) * 100 + 1e-6)))
                rule = int(pct / 100 * int(cb + 1e-3) + 1e-6)
                a = float(old["full"]["CB_HITC", y][me].sum())
                b = float(new["full"]["CB_HITC", y][me].sum())
                # the payer must be one of the couple
                pb = [t["who"][i][0] for i in np.flatnonzero(new["full"]["CB_HITC", y][me])]
                pa = [t["who"][i][0] for i in np.flatnonzero(old["full"]["CB_HITC", y][me])]
            else:
                if old["full"]["net_income", y].dtype.kind == "U" or new["full"]["net_income", y].dtype.kind == "U":
                    continue
                def shares(o):
                    n = o["full"]["net_income", y].astype(float)[me]
                    l = o["law"]["net_income", y].astype(float)[me]
                    return bool(np.abs(n - l).max() > 0.01)
                a, b = shares(old), shares(new)
                ta, tb = (o["full"]["income_tax", y].astype(float)[me].sum() for o in (old, new))
                may = t["couple"] and t["how"] not in ("notmarried",)
                pa = pb = []
                if a == b and abs(ta - tb) < 0.01:
                    tot[0] += 1
                    continue
                good = (b and may) or (not b and not may)
                a, b, rule = ta, tb, (min(ta, tb) if may else max(ta, tb))
                if good and abs(b - rule) > 0.01:
                    pass
            da, db = abs(a - rule), abs(b - rule)
            tot[0] += 1
            tot[5] += db > 1.01
            if db < da - 0.01:
                tot[1] += 1
                tot[3] = max(tot[3], da - db)
                nearer.add(t["h"])
            if db > da + 0.01:
                tot[2] += 1
                tot[4] = max(tot[4], db - da)
                further.add(t["h"])
            if abs(a - b) > 0.01 or db > 1.01 or pa != pb:
                k = (t["shape"], t["how"], "20+" if t["gap"] >= 20 else "", "further" if db > da + 0.01 else "nearer" if db < da - 0.01 else "same", ",".join(pa), ",".join(pb))
                c = kinds.setdefault(k, [0, None])
                c[0] += 1
                size = abs(db - da)
                if c[1] is None or size > c[1][0]:
                    c[1] = (size, y, a, b, rule, " ".join(f"{w[0]}{w[1]}:{w[3]}" for w in t["who"]))
    lines.append(f"{style} RESULTS {tot[0]} nearer {tot[1]} (homes {len(nearer)}, most {tot[3]:.0f}) further {tot[2]} (homes {len(further)}, most {tot[4]:.0f}); off the rule {tot[5]}")
    for k, c in sorted(kinds.items(), key=lambda x: (x[0][3], -x[1][1][0])):
        if k[3] != "same" or c[1][3] != c[1][4]:
            _, y, a, b, rule, who = c[1]
            lines.append(f" {'/'.join(k)} x{c[0]}: {y} main {a:.0f} branch {b:.0f} rule {rule:.0f} [{who}]")
    return lines


def deephomes(y, mixed):
    """The ten homes of the change's own test, and ten of this file's."""
    if mixed == "own":
        s, _ = homes(31, 11, [y], "none")
        for u in s["benunits"].values():
            u.pop("universal_credit", None)
        for i, p in enumerate(s["people"].values()):
            if i % 7 == 0:
                p["age"] = {y: 81}
        return s
    P, B, H = {}, {}, {}
    for i in range(10):
        old = i < 3
        P[f"a{i}"] = {"age": {y: 72 if old else 32}, "employment_income": {y: 80000 - i * 4000}, "property_income": {y: i * 720}, "savings_interest_income": {y: i * 500}, "marital_status": {y: "MARRIED"}, "would_claim_marriage_allowance": {y: True}}
        P[f"b{i}"] = {"age": {y: 72 if old else 31}, "employment_income": {y: i * 2300}, "self_employment_income": {y: (i - 3) * 810}, "marital_status": {y: "MARRIED"}, "would_claim_marriage_allowance": {y: True}}
        m = [f"a{i}", f"b{i}"]
        if not old:
            P[f"c{i}"] = {"age": {y: 2}, "marital_status": {y: "SINGLE"}}
            m.append(f"c{i}")
        B[f"u{i}"] = {"members": m, "is_married": {y: True}, "would_claim_child_benefit": {y: True}, "child_benefit_opts_out": {y: False}}
        H[f"h{i}"] = {"members": m, "region": {y: "LONDON"}}
    return {"people": P, "benunits": B, "households": H}


def depth(sim, v, y):
    """Most Python frames in use at once, with the limit out of the way."""
    frame, base = sys._getframe(), 0
    while frame:
        base, frame = base + 1, frame.f_back
    now, top = 0, 0

    def watch(frame, event, arg):
        nonlocal now, top
        if event == "call":
            now += 1
            top = max(top, now)
        elif event == "return":
            now -= 1

    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(6000)
    sys.setprofile(watch)
    try:
        value = float(np.asarray(sim.calculate(v, y), dtype=float).sum())
    finally:
        sys.setprofile(None)
        sys.setrecursionlimit(limit)
    return top, base, round(value, 2)


def attempt(sim, v, y):
    try:
        return round(float(np.asarray(sim.calculate(v, y), dtype=float).sum()), 2)
    except Exception as error:
        return type(error).__name__


def job_deep(kind, part):
    from policyengine_uk import Simulation

    out, began = {}, time.time()
    ys = [2017, 2024, 2022, 2026, 2019, 2028, 2016, 2015, 2021, 2030]
    for y in ys[part::3]:
        for v in ("winter_fuel_allowance", "household_net_income", "income_tax"):
            s = deephomes(y, kind)
            for name, ref in (("none", None), ("split", {IT: {ALL: True}}), ("otheryear", {IT: {"2026" if y != 2026 else "2027": True}}), ("all4", {p: {ALL: True} for p in (IT, MA, CB, SCP)})):
                if time.time() - began > 800:
                    out["cut"] = "time"
                    return out
                plain = attempt(Simulation(situation=copy.deepcopy(s), reform=ref), v, y)
                top, base, value = depth(Simulation(situation=copy.deepcopy(s), reform=ref), v, y)
                first = ""
                if name == "split":
                    sim = Simulation(situation=copy.deepcopy(s), reform=ref)
                    keep = sys.setrecursionlimit
                    sys.setrecursionlimit = lambda n: None
                    try:
                        one = attempt(sim, "cps_elects_to_split_income", y)
                        first = f"asked first ({one}) {attempt(sim, v, y)}"
                    finally:
                        sys.setrecursionlimit = keep
                out[f"{y} {v} {name}"] = f"{plain} depth {top}+{base} full {value} {first}"
    return out


def job_threads(kind):
    from policyengine_uk import Simulation

    y, v = 2017, "winter_fuel_allowance"
    sims = [Simulation(situation=deephomes(y, kind), reform={IT: {ALL: True}}) for _ in range(12)]
    alone = attempt(sims[0], v, y)
    limit = sys.getrecursionlimit()
    old = sys.getswitchinterval()
    out = {"alone": f"{alone} limit {limit} -> {sys.getrecursionlimit()}"}
    with ThreadPoolExecutor(4) as pool:
        out["12 at 4 at once"] = str(list(pool.map(lambda s: attempt(s, v, y), sims[1:9]))) + f" limit after {sys.getrecursionlimit()}"
    sims = [Simulation(situation=deephomes(y, kind), reform={IT: {ALL: True}}) for _ in range(8)]
    sys.setswitchinterval(0.0005)
    with ThreadPoolExecutor(8) as pool:
        out["8 at 8 at once"] = str(list(pool.map(lambda s: attempt(s, v, y), sims))) + f" limit after {sys.getrecursionlimit()}"
    sys.setswitchinterval(old)
    # Another thread of the server sets its own higher limit in the meantime.
    sim = Simulation(situation=deephomes(y, kind), reform={IT: {ALL: True}})
    keep, seen = sys.setrecursionlimit, []
    stop = threading.Event()

    def patched(n):
        keep(n)
        seen.append(n)
        if n == 1100:
            keep(3000)

    sys.setrecursionlimit = patched
    try:
        attempt(sim, v, y)
    finally:
        sys.setrecursionlimit = keep
    out["other caller set 3000 meanwhile"] = f"calls {seen} limit after {sys.getrecursionlimit()}"
    sys.setrecursionlimit(limit)
    return out


def numbered(sim, years):
    person = sim.persons
    for y in years:
        sim.set_input("person_id", y, np.arange(person.count) + 1)
        for entity in ("benunit", "household"):
            population = sim.populations[entity]
            sim.set_input(f"{entity}_id", y, np.arange(population.count) + 1)
            sim.set_input(f"person_{entity}_id", y, np.asarray(population.members_entity_id) + 1)
    return sim


def job_saved(style):
    from policyengine_uk import Simulation
    from policyengine_uk.data import UKSingleYearDataset

    out = {}
    y = 2025
    s, info = homes(8200 + STYLES.index(style), 33, [y], style)
    for h in s["households"].values():
        h.update({"council_tax": {y: 0}, "tenure_type": {y: "OWNED_OUTRIGHT"}, "household_weight": {y: 1}})
    for name, ref in (("none", None), ("CB", {CB: {ALL: True}}), ("IT", {IT: {ALL: True}}), ("MA", {MA: {ALL: True}}), ("SCP", {SCP: {ALL: True}}), ("CB2025", {CB: {"2025": True}})):
        direct = table(Simulation(situation=copy.deepcopy(s), reform=ref), KEYS, [y])
        data = UKSingleYearDataset.from_simulation(numbered(Simulation(situation=copy.deepcopy(s), reform=ref), [y]), y)
        path = f"/tmp/zz-{os.getpid()}-{style}-{name}.h5"
        data.save(path)
        back = table(Simulation(dataset=UKSingleYearDataset(path), reform=ref), KEYS, [y])
        os.unlink(path)
        found = {}
        for k in direct:
            a, b = direct[k], back[k]
            if a.shape != b.shape or a.dtype.kind == "U" or b.dtype.kind == "U":
                found[k[0]] = f"{a.shape} {b.shape} {a[:1]} {b[:1]}"
            elif np.abs(a.astype(float) - b.astype(float)).max() > 0.01:
                d = b.astype(float) - a.astype(float)
                found[k[0]] = f"{int((np.abs(d) > 0.01).sum())} [{d.min():.0f},{d.max():.0f}]"
        out[name] = str(found)
    return out


def job_marriage(kind):
    """Who may split, home by home: alone, and all in one simulation."""
    from policyengine_uk import Simulation

    y = 2026
    M, S = {"marital_status": "MARRIED"}, {"marital_status": "SINGLE"}
    C = {"is_claimant_or_partner": True}
    N = {"is_claimant_or_partner": False}
    pair = lambda a, b, x={}, z={}: [(a, 100000, x), (b, 0, z), (4, 0, {})]
    homes_ = {
        "blank": (pair(40, 38), {}),
        "true": (pair(40, 38), {"is_married": True}),
        "false": (pair(40, 38), {"is_married": False}),
        "false+status": (pair(40, 38, M, M), {"is_married": False}),
        "false+roles": (pair(40, 38, C, C), {"is_married": False}),
        "status only": (pair(40, 38, M, M), {}),
        "status single": (pair(40, 38, S, S), {}),
        "cohabit relation": (pair(40, 38), {"relation_type": "COUPLE"}),
        "gap25 blank": (pair(60, 35), {}),
        "gap25 true": (pair(60, 35), {"is_married": True}),
        "gap25 status": (pair(60, 35, M, M), {}),
        "gap25 true+status": (pair(60, 35, M, M), {"is_married": True}),
        "gap25 false+status": (pair(60, 35, M, M), {"is_married": False}),
        "gap25 roles": (pair(60, 35, C, C), {}),
        "gap25 roles false": (pair(60, 35, N, N), {"is_married": True}),
        "gap25 status, partner not": (pair(60, 35, dict(M, **C), dict(M, **N)), {"is_married": True}),
        "son19 blank": ([(46, 100000, {}), (44, 0, {}), (19, 0, {})], {}),
        "son19 lone true": ([(46, 100000, {}), (19, 0, {})], {}),
        "son25 lone": ([(47, 100000, {}), (25, 0, {})], {}),
        "son25 couple+status": ([(47, 100000, M), (45, 0, M), (25, 0, S)], {"is_married": True}),
        "three gen": ([(70, 0, {}), (45, 100000, {}), (43, 0, {}), (4, 0, {})], {}),
        "three gen status": ([(70, 0, S), (45, 100000, M), (43, 0, M), (4, 0, S)], {"is_married": True}),
        "teen17 status": (pair(20, 17, M, M), {"is_married": True}),
    }
    def build(names):
        P, B, H = {}, {}, {}
        for i, n in enumerate(names):
            who, u = homes_[n]
            m = []
            for k, (age, pay, extra) in enumerate(who):
                P[f"p{i}_{k}"] = {"age": {y: age}, "employment_income": {y: pay}, **{a: {y: b} for a, b in extra.items()}}
                m.append(f"p{i}_{k}")
            B[f"u{i}"] = {"members": m, "universal_credit": {y: 0}, **{a: {y: b} for a, b in u.items()}}
            H[f"h{i}"] = {"members": m, "region": {y: "LONDON"}}
        return {"people": P, "benunits": B, "households": H}
    out = {}
    def tax(names):
        sim = Simulation(situation=build(names), reform={IT: {ALL: True}})
        t = np.asarray(sim.calculate("income_tax", y), dtype=float) - np.asarray(sim.calculate("CB_HITC", y), dtype=float)
        e = np.asarray(sim.calculate("cps_elects_to_split_income", y))
        u = np.asarray(sim.populations["benunit"].members_entity_id)
        return [(round(float(t[u == i].sum()), 2), "".join(str(int(x)) for x in e[u == i])) for i in range(len(names))]
    alone = {n: tax([n])[0] for n in homes_}
    together = dict(zip(homes_, tax(list(homes_))))
    for n in homes_:
        out[n] = f"alone {alone[n]} together {together[n]}"
    return out


def job_stack(kind):
    """The variables under way when the split passes 1,000 frames."""
    import traceback

    from policyengine_uk import Simulation

    out = {}
    for y, v, k in ((2017, "winter_fuel_allowance", "test"), (2017, "household_net_income", "test"), (2017, "winter_fuel_allowance", "own")):
        sim = Simulation(situation=deephomes(y, k), reform={IT: {ALL: True}})
        keep = sys.setrecursionlimit
        sys.setrecursionlimit = lambda n: None
        try:
            sim.calculate(v, y)
            out[f"{y} {v} {k}"] = "ok"
        except BaseException as error:
            while error.__cause__ or error.__context__:
                error = error.__cause__ or error.__context__
            chain, tb, n = [], error.__traceback__, 0
            while tb:
                f = tb.tb_frame
                n += 1
                if f.f_code.co_name in ("_calculate", "_run_formula"):
                    name = f.f_locals.get("variable_name") or getattr(f.f_locals.get("variable"), "name", None)
                    this = f.f_locals.get("self")
                    tag = f"{name}@{getattr(this, 'branch_name', '')}"
                    if not chain or chain[-1][1] != tag:
                        chain.append((n, tag))
                tb = tb.tb_next
            out[f"{y} {v} {k}"] = f"{type(error).__name__} frames {n}: " + " > ".join(f"{a}:{b}" for a, b in chain)
        finally:
            sys.setrecursionlimit = keep
    return out


def job_frames(kind):
    """The lowest caller depth at which each side fails, for one call."""
    from policyengine_uk import Simulation

    def under(n, f):
        return f() if n == 0 else under(n - 1, f)

    out = {}
    for y, v, k in ((2017, "winter_fuel_allowance", "test"), (2026, "income_tax", "own"), (2026, "household_net_income", "own"), (2022, "household_net_income", "own")):
        row = []
        for extra in (0, 10, 25, 50, 80, 120, 200):
            sim = Simulation(situation=deephomes(y, k), reform={IT: {ALL: True}})
            row.append(f"+{extra} {under(extra, lambda: attempt(sim, v, y))}")
        out[f"{y} {v} {k}"] = "; ".join(row)
    return out


JOBS = {}
for st in STYLES:
    JOBS[f"cb-{st}"] = (job_draw, (st, CB))
    JOBS[f"it-{st}"] = (job_draw, (st, IT))
for k in ("test", "own"):
    for part in range(3):
        JOBS[f"deep-{k}-{part}"] = (job_deep, (k, part))
    JOBS[f"threads-{k}"] = (job_threads, (k,))
for st in ("none", "mixed", "roles"):
    JOBS[f"saved-{st}"] = (job_saved, (st,))
JOBS["saved-head"] = (job_saved, ("head",))
JOBS["saved-elderclaimant"] = (job_saved, ("elderclaimant",))
def job_reload(style):
    from policyengine_uk import Simulation
    from policyengine_uk.data import UKSingleYearDataset

    y, out = 2025, {}
    for seed in (8200 + STYLES.index("mixed"), 91, 92, 93):
        s, info = homes(seed, 33, [y], "mixed")
        for h in s["households"].values():
            h.update({"council_tax": {y: 0}, "tenure_type": {y: "OWNED_OUTRIGHT"}, "household_weight": {y: 1}})
        ref = {IT: {ALL: True}}
        one = Simulation(situation=copy.deepcopy(s), reform=ref)
        data = UKSingleYearDataset.from_simulation(numbered(Simulation(situation=copy.deepcopy(s), reform=ref), [y]), y)
        path = f"/tmp/zz-{os.getpid()}-reload-{seed}.h5"
        data.save(path)
        two = Simulation(dataset=UKSingleYearDataset(path), reform=ref)
        os.unlink(path)
        a, b = (np.asarray(x.calculate("income_tax", y), dtype=float) for x in (one, two))
        ea, eb = (np.asarray(x.calculate("cps_elects_to_split_income", y)) for x in (one, two))
        index = {n: i for i, n in enumerate(s["people"])}
        for t in info:
            me = [index[f"{w[0]}{t['h']}"] for w in t["who"]]
            bits = lambda e: "".join(str(int(e[i])) for i in me)
            p = s["people"]
            who = " ".join(f"{w[0]}{w[1]}:{w[3]}" for w in t["who"])
            out[f"{seed}/{t['h']} {t['shape']} {t['how']} [{who}]"] = f"{a[me].sum():.0f}({bits(ea)}) reload {b[me].sum():.0f}({bits(eb)})"
    return out


JOBS["reload"] = (job_reload, ("mixed",))
JOBS["marriage"] = (job_marriage, ("",))
JOBS["stack"] = (job_stack, ("",))
JOBS["frames"] = (job_frames, ("",))


def main_tree():
    root = "/tmp/zz-main"
    with open("/tmp/zz-main.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not os.path.exists(root + "/done"):
            subprocess.run(["git", "fetch", "--quiet", "--depth=1", "https://github.com/PolicyEngine/policyengine-uk", MAIN], check=True)
            os.makedirs(root)
            tar = subprocess.run(["git", "archive", MAIN], check=True, capture_output=True).stdout
            subprocess.run(["tar", "x", "-C", root], input=tar, check=True)
            open(root + "/done", "w").close()
    return root


def side(job, root):
    out = f"/tmp/zz-{job}-{os.path.basename(root)}.pickle"
    done = subprocess.run([sys.executable, os.path.abspath(__file__), job, out, root], cwd=root, env=dict(os.environ, PYTHONPATH=root), capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-1500:]
    with open(out, "rb") as f:
        found = pickle.load(f)
    assert found["file"].startswith(root + "/"), found["file"]
    return found["result"], found["secs"]


def compare(job):
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    root = main_tree()
    with ThreadPoolExecutor(2) as pool:
        (old, t0), (new, t1) = pool.map(lambda r: side(job, r), (root, here))
    lines = [f"JOB {job} secs {t0:.0f} {t1:.0f}"]
    if job[:3] in ("cb-", "it-"):
        return lines + show_draw(*JOBS[job][1], old, new)
    if job == "reload":
        old, new = ({k: v for k, v in x.items() if old.get(k) != new.get(k) or new[k].split(" reload ")[0] != new[k].split(" reload ")[1]} for x in (dict(old), dict(new)))
    for k in list(new) + [k for k in old if k not in new]:
        lines.append(f"{k}: main {old.get(k)} | branch {new.get(k)}")
    return lines


if __name__ == "__main__":
    import warnings

    warnings.filterwarnings("ignore")
    sys.path[:] = [sys.argv[3]] + [p for p in sys.path if not p.endswith("policyengine_uk/tests")]
    import policyengine_uk

    began = time.time()
    fn, args = JOBS[sys.argv[1]]
    result = fn(*args)
    with open(sys.argv[2], "wb") as f:
        pickle.dump({"result": result, "file": policyengine_uk.__file__, "secs": time.time() - began}, f)
else:
    import base64
    import zlib

    import pytest

    @pytest.mark.parametrize("job", list(JOBS))
    def test_job(job):
        text = "\n".join(line[:4000] for line in compare(job))
        packed = base64.b64encode(zlib.compress(text.encode(), 9)).decode()
        tag = list(JOBS).index(job)
        pytest.fail("\n".join(f"Z{tag:02d}{k:02d}:" + packed[380 * k : 380 * k + 380] for k in range(len(packed) // 380 + 1)), pytrace=False)
