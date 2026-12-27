"""Throwaway reader's table: made-up London families against hand sums."""
import hashlib
from collections import Counter, defaultdict
import numpy as np
import pytest
from policyengine_uk import Simulation

CT = 2146.76
M, K, N = "MERTON", "KINGSTON_UPON_THAMES", "NEWHAM"
AMT = {  # single 25+/lone parent, single <25, couple, child, DP s/c, SDP s, EDP s/c
    2023: (84.80, 67.20, 133.30, 77.78, 39.85, 56.80, 76.40, 19.55, 27.90),
    2025: (92.05, 72.90, 144.65, 84.66, 43.20, 61.65, 82.90, 21.20, 30.25),
    2026: (95.55, 75.65, 150.15, 87.88, 44.85, 64.00, 86.05, 22.00, 31.40),
}
ND = {
    (M, 2025): ((0, 5.00), (266, 10.20), (463, 12.80), (577, 15.35)),
    (M, 2026): ((0, 5.20), (279, 10.60), (485, 13.30), (605, 15.95)),
    (K, 2025): ((0, 5.32), (256, 10.90), (445, 13.67), (554, 16.38)),
    (K, 2026): ((0, 5.64), (279, 11.50), (485, 14.43), (605, 17.31)),
    (N, 2023): ((0, 6.60), (183, 13.10), (316, 16.50), (394, 19.80)),
    (N, 2025): ((0, 7.26), (183, 14.41), (316, 18.15), (394, 21.78)),
    (N, 2026): ((0, 7.54), (183, 14.96), (316, 18.84), (394, 22.61)),
}
RATE = {(N, 2023): (0.9, 0.2), (N, 2025): (0.8, 0.25), (N, 2026): (0.7, 0.25)}
BENEFIT = {
    "pip": {"pip_dl_category": "STANDARD"},
    "dla": {"dla_sc_category": "MIDDLE"},
    "sda": {"sda_reported": 4000.0},
    "blind": {"is_blind": True},
}


def draw(rng, year, council, special):
    kind = rng.choice(["single", "couple", "lone"], p=[0.35, 0.35, 0.3])
    age = int(rng.choice([22, 28, 40, 55]))
    f = dict(year=year, council=council, kind=kind, special=special, kids=0)
    if kind != "single":
        f["kids"] = int(rng.integers(1, 3)) if kind == "lone" else int(rng.integers(0, 3))
        age = max(age, 28)
    single, young, couple, child = AMT[year][:4]
    aa = 52 * (couple if kind == "couple" else young if age < 25 else single) + 52 * child * f["kids"]
    top = 11000 if council != N else 6500
    pay = aa + rng.uniform(-1500, top)
    pay = pay + 0.28 * max(0, pay - 12570)
    both = kind == "couple" and rng.random() < 0.5
    shares = [rng.uniform(0.5, 0.9), 0] if both else [1.0]
    if both:
        shares[1] = 1 - shares[0]
    f["adults"] = []
    for s in shares:
        a = dict(age=age, pay=round(pay * s, 2), hours=int(rng.choice([10, 16, 20, 30, 37])), trade=0.0, pension=0.0)
        r = rng.random()
        if r < 0.15:
            a["trade"] = round(rng.uniform(500, 5000), 2)
            a["pay"] = round(max(1500, a["pay"] - a["trade"]), 2)
        elif r < 0.27:
            a["trade"] = -round(rng.uniform(300, 3000), 2)
        if rng.random() < 0.2:
            a["pension"] = round(0.05 * a["pay"], 2)
        est = 0.2 * max(0, a["pay"] - a["pension"] - 12570)
        q = rng.random()
        if q < 0.3:
            rep = 0.0
        elif q < 0.55:
            rep = est * rng.uniform(0.2, 0.95)
        elif q < 0.65:
            rep = est
        elif q < 0.93 or a["trade"]:
            rep = est + rng.uniform(20, 1500)
        else:
            rep = None
        a["report"] = None if rep is None else round(rep, 2)
        a["tax"] = est if rep is None else a["report"]
        f["adults"].append(a)
    if kind == "couple" and len(f["adults"]) == 1:
        f["adults"].append(dict(age=age, pay=0.0, hours=0, trade=0.0, pension=0.0, report=None, tax=0.0))
    f["nd"] = None
    if rng.random() < 0.3:
        f["nd"] = dict(age=int(rng.choice([20, 24, 30])), pay=round(rng.uniform(3000, 36000), 2), hours=int(rng.choice([8, 20, 37])))
    if f["nd"]:
        for a in f["adults"]:
            a["age"] = 50
        f["nd"]["age"] = 22
    f["benefit"], f["flag"], f["care"] = None, False, 0.0
    if special:
        if special == "childcare":
            f["care"] = round(rng.uniform(500, 9000), 2)
            if not f["kids"]:
                f["kids"] = 1
        else:
            f["benefit"] = special.split("-")[0]
            f["flag"] = special.endswith("-flag")
    return f


def scheme(f, class1, sda=0.0, ca=0.0):
    y, c = f["year"], f["council"]
    single, young, couple, child, dps, dpc, sdp, eds, edc = AMT[y]
    two = f["kind"] == "couple"
    aa = couple if two else (young if f["kind"] == "single" and f["adults"][0]["age"] < 25 else single)
    aa += child * f["kids"]
    dis = f["benefit"] is not None
    if dis:
        aa += dpc if two else dps  # Sch 3 paras 9 and 10(1)(a)
        if f["benefit"] == "pip":
            aa += edc if two else eds  # para 12
        if f["benefit"] in ("pip", "dla") and not two and not f["nd"]:
            aa += sdp  # para 11(2)(a)
    earn, unearned = 0.0, 0.0
    for a, ni in zip(f["adults"], class1):
        earn += max(0, a["pay"] - a["tax"] - ni - a["pension"] / 2) + max(0, a["trade"])
    if f["benefit"] == "sda":
        unearned += sda
    x = f.get("x")
    if x == "carer":
        aa += 48.15; unearned += ca
    if x == "dchild":
        aa += 84.46
    if x == "capital":
        unearned += 13 * 52
    if x == "maintenance":
        unearned += 2000 - 780
    if x == "pension":
        a = f["adults"][0]; w = a["pay"] - a["pension"]
        total = 0.2 * max(0, w + 4000 - 12570)
        unearned += 4000 - min(total - 0.2 * max(0, w - 12570), max(0, total - a["tax"]))
    if x == "smp":
        pass
    lone = f["kind"] == "lone"
    base = 25 if lone else 20 if dis else 10 if two else 5
    if x == "carer" and not lone:
        base = 10
    hrs = [a["hours"] for a in f["adults"]]
    ages = [a["age"] for a in f["adults"]]
    cond = (
        any(h >= 30 and g >= 25 for h, g in zip(hrs, ages))
        or (lone and hrs[0] >= 16)
        or (two and c == N and f["kids"] and max(hrs) >= 16)
        or (dis and hrs[0] >= 16)
    )
    care = 0.0
    if f["care"] and ((lone and hrs[0] >= 16) or (two and min(hrs) >= 16) or (two and dis and max(hrs) >= 16)):
        care = min(f["care"], 175 * 52)
    extra = 17.10 if cond and earn > 0 and round(earn, 2) >= round((base + 17.10) * 52 + care, 2) else 0
    disregard = min(earn, (base + extra) * 52)
    income = max(0, earn - disregard - care) + unearned
    rate, taper = RATE.get((c, y), (1.0, 0.2))
    nd = 0.0
    if f["nd"] and f["benefit"] not in ("pip", "dla", "blind"):
        band = f["nd"]["pay"] / 52 if f["nd"]["hours"] >= 16 else 0
        nd = [v for t, v in ND[(c, y)] if band >= t][-1] * 52
    return max(0, CT * rate - taper * max(0, income - 52 * aa) - nd)


def people_of(f, reports):
    y = f["year"]
    out = {}
    for i, a in enumerate(f["adults"]):
        p = dict(age=a["age"], employment_income=a["pay"], weekly_hours=a["hours"], self_employment_income=a["trade"], employee_pension_contributions=a["pension"])
        if reports and a["report"] is not None:
            p["employment_income_tax_paid"] = a["report"]
        if i == 0:
            p["is_household_head"] = True
        if i == 0 and f["benefit"]:
            p.update(BENEFIT[f["benefit"]])
            if f["flag"]:
                p.update(is_disabled_for_benefits=True, uc_limited_capability_for_WRA=False)
        p.update(f.get("extra", {}) if i == 0 else {})
        if f.get("x") == "carer" and i == 1:
            p.update(care_hours=40)
        if f.get("x") == "pension" and i == 0:
            p.update(private_pension_income=4000.0, age=58)
        if f.get("x") == "pension" and i == 1:
            p.update(age=58)
        if f.get("x") == "maintenance" and i == 0:
            p.update(spousal_maintenance_income=2000.0)
        if f.get("x") == "smp" and i == 0:
            half = round(p["employment_income"] / 2, 2)
            p.update(statutory_maternity_pay=round(p["employment_income"] - half, 2), employment_income=half)
        out[f"a{i}"] = p
    for j in range(f["kids"]):
        out[f"k{j}"] = dict(age=5 + 4 * j)
    if f.get("x") == "dchild":
        out["k0"]["dla_sc_category"] = "MIDDLE"
    if f["care"]:
        out["k0"]["childcare_expenses"] = f["care"]
    return out


def simulate(families, reports):
    y = families[0]["year"]
    people, units, homes = {}, {}, {}
    ref = []
    for h, f in enumerate(families):
        mine = {f"h{h}{n}": v for n, v in people_of(f, reports).items()}
        ref.append((len(people), len(f["adults"]), len(units)))
        members = list(mine)
        unit = {"would_claim_uc": {y: False}, "would_claim_council_tax_reduction": {y: True}, "would_claim_WTC": {y: False}, "would_claim_CTC": {y: False}, "is_married": {y: False}}
        units[f"u{h}"] = {"members": list(members), **unit}
        if f["nd"]:
            mine[f"h{h}nd"] = dict(age=f["nd"]["age"], employment_income=f["nd"]["pay"], weekly_hours=f["nd"]["hours"])
            units[f"u{h}n"] = {"members": [f"h{h}nd"], **unit}
        people.update({n: {k: {y: v} for k, v in p.items()} for n, p in mine.items()})
        homes[f"h{h}"] = {"members": list(mine), "region": {y: "LONDON"}, "local_authority": {y: f["council"]}, "council_tax": {y: CT}}
        if f.get("x") == "capital":
            homes[f"h{h}"]["savings"] = {y: 9100.0}
    # Assessments not given default to the model's own rule only if nobody gives one.
    sim = Simulation(situation={"people": people, "benunits": units, "households": homes})
    award = np.asarray(sim.calculate("council_tax_reduction", y), float)
    ni = np.asarray(sim.calculate("ni_class_1_employee", y), float)
    sda = np.asarray(sim.calculate("sda", y), float)
    global SDA, CA
    ca = np.asarray(sim.calculate("carers_allowance", y), float)
    CA = [ca[s:s + n].sum() for s, n, _ in ref]
    SDA = [sda[s] for s, _, _ in ref]
    return award, [[ni[s + i] for i in range(n)] for s, n, _ in ref]



def test_other_kinds():
    fams = []
    for council in (M, K, N):
        for x in ("carer", "dchild", "capital", "maintenance", "pension", "smp"):
            if x == "capital" and council == N:
                continue
            rng = np.random.default_rng(len(x) * 31 + len(council))
            got = 0
            while got < 25:
                f = draw(rng, 2026, council, None)
                if any(a["trade"] for a in f["adults"]) or f["nd"]:
                    continue
                if x == "carer" and not (f["kind"] == "couple" and f["adults"][1]["pay"] == 0):
                    continue
                if x in ("dchild", "maintenance") and not f["kids"]:
                    continue
                if x == "smp" and f["adults"][0]["pension"]:
                    continue
                f["x"] = x
                fams.append(f); got += 1
    # one simulation for each kind and council, so that no entry reaches another family (#3350)
    main, here, hand = [], [], []
    from itertools import groupby
    for _, g in groupby(fams, key=lambda f: (f["council"], f["x"])):
        g = list(g)
        a, ni = simulate(g, True); sda, ca = SDA, CA
        b, _ = simulate(g, False)
        here += list(a); main += list(b); hand += [scheme(f, n, 0, c) for f, n, c in zip(g, ni, ca)]
    main, here, hand = map(np.array, (main, here, hand))
    em, eh = abs(main - hand), abs(here - hand)
    rows = defaultdict(lambda: [0] * 7)
    for i, f in enumerate(fams):
        r = rows[f["x"] + " " + f["council"][:3]]
        r[0] += 1; r[1] += here[i] > main[i] + 0.02; r[2] += here[i] < main[i] - 0.02
        r[3] += eh[i] < em[i] - 0.02; r[4] += eh[i] > em[i] + 0.02; r[5] = max(r[5], round(eh[i] - em[i], 2)); r[6] += eh[i] <= 0.02
    out = ["n up down nearer further max_further exact"] + [f"{k} | " + " ".join(str(round(float(v), 2)) for v in r) for k, r in sorted(rows.items())]
    seen = Counter()
    for i, f in enumerate(fams):
        if eh[i] > 0.02 and seen[f["x"]] < 3:
            seen[f["x"]] += 1
            ad = ";".join(f"{a['age']}y {a['pay']} h{a['hours']} pe{a['pension']} rep{a['report']}" for a in f["adults"])
            out.append(f"INEXACT {f['x']} {f['council'][:3]} {f['kind']} k{f['kids']} [{ad}] main {main[i]:.2f} here {here[i]:.2f} hand {hand[i]:.2f}")
    pytest.fail("\n".join(out), pytrace=False)


def test_partner():
    def fam(**b):
        return dict(year=2026, council=M, kind="couple", special=None, kids=0, nd=None, benefit=None, flag=False, care=0.0, x=None,
                    adults=[dict(age=40, pay=20000.0, hours=25, trade=0.0, pension=0.0, report=600.0, tax=600.0), dict(age=42, pay=0.0, hours=0, trade=0.0, pension=0.0, report=None, tax=0.0)])
    a, ni = simulate([fam()], True); b, _ = simulate([fam()], False)
    pytest.fail(f"partner plain main {b[0]:.2f} here {a[0]:.2f} hand {scheme(fam(), ni[0]):.2f}", pytrace=False)
