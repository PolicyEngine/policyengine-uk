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


def scheme(f, class1, sda=0.0):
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
    lone = f["kind"] == "lone"
    base = 25 if lone else 20 if dis else 10 if two else 5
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
        out[f"a{i}"] = p
    for j in range(f["kids"]):
        out[f"k{j}"] = dict(age=5 + 4 * j)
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
    # Assessments not given default to the model's own rule only if nobody gives one.
    sim = Simulation(situation={"people": people, "benunits": units, "households": homes})
    award = np.asarray(sim.calculate("council_tax_reduction", y), float)
    ni = np.asarray(sim.calculate("ni_class_1_employee", y), float)
    sda = np.asarray(sim.calculate("sda", y), float)
    global SDA
    SDA = [sda[s] for s, _, _ in ref]
    return award, [[ni[s + i] for i in range(n)] for s, n, _ in ref]


SPECIALS = ["childcare", "pip-flag", "pip-noflag", "dla-noflag", "sda-noflag", "blind-noflag"]


def drawn():
    fams = []
    for year, council, n in [(2026, M, 170), (2026, K, 170), (2026, N, 170), (2025, M, 170), (2025, K, 170), (2025, N, 170), (2023, N, 120)]:
        rng = np.random.default_rng(year * 7 + len(council) * 1000003)
        fams += [draw(rng, year, council, None) for _ in range(n)]
        fams += [draw(rng, year, council, s) for s in SPECIALS for _ in range(8)]
    return fams


def label(f):
    if f["special"]:
        return f["special"]
    if f["nd"] and f["council"] != N and f["year"] == 2025:
        return "ordinary, grown-up child, M/K 2025"
    return "ordinary"


def test_table():
    fams = drawn()
    out = []
    main, here, hand = np.zeros(len(fams)), np.zeros(len(fams)), np.zeros(len(fams))
    for year in (2023, 2025, 2026):
        # Flagged people apart: an assessment entered for one person reaches the others (#3350).
        for flagged in (False, True):
            idx = [i for i, f in enumerate(fams) if f["year"] == year and f["flag"] == flagged]
            group = [fams[i] for i in idx]
            a, ni = simulate(group, True)
            b, _ = simulate(group, False)
            here[idx], main[idx] = a, b
            hand[idx] = [scheme(f, n, d) for f, n, d in zip(group, ni, SDA)]
    out.append(f"families {len(fams)} sum with report {here.sum():.2f} sum without {main.sum():.2f} sum hand {hand.sum():.2f}")
    out.append("sha with " + hashlib.sha1(",".join(f"{x:.1f}" for x in here).encode()).hexdigest()[:12] + " without " + hashlib.sha1(",".join(f"{x:.1f}" for x in main).encode()).hexdigest()[:12])
    em, eh = np.abs(main - hand), np.abs(here - hand)
    tol = 0.02
    rows = defaultdict(lambda: [0] * 8)
    for i, f in enumerate(fams):
        for key in ((label(f), ""), *([(label(f), f["council"][:3] + str(f["year"]))] if not f["special"] else []), ("ALL", ""), ("ORDINARY" if not f["special"] else "SPECIAL", f["council"][:3])):
            r = rows[key]
            r[0] += 1
            r[1] += here[i] > main[i] + tol
            r[2] += here[i] < main[i] - tol
            r[3] += eh[i] < em[i] - tol
            r[4] += eh[i] > em[i] + tol
            r[5] = max(r[5], round(em[i] - eh[i], 2))
            r[6] = max(r[6], round(eh[i] - em[i], 2))
            r[7] += eh[i] <= tol
    out.append("kind | n up down nearer further max_nearer max_further exact_here")
    for k in sorted(rows):
        r = rows[k]
        out.append(f"{k[0]} {k[1]} | " + " ".join(str(round(float(x), 2)) for x in r))
    def show(i):
        f = fams[i]
        ad = ";".join(f"{a['age']}y {a['pay']} h{a['hours']} tr{a['trade']} pe{a['pension']} rep{a['report']}" for a in f["adults"])
        return f"{f['council'][:3]}{f['year']} {f['kind']} k{f['kids']} {f['special']} care{f['care']} nd{f['nd'] and (f['nd']['pay'], f['nd']['hours'])} [{ad}] main {main[i]:.2f} here {here[i]:.2f} hand {hand[i]:.2f}"
    order = np.argsort(-(eh - em))
    for lab in ["ordinary, grown-up child, M/K 2025", "ordinary"] + SPECIALS:
        n = 0
        for i in order:
            if label(fams[i]) == lab and eh[i] > em[i] + tol and n < 2:
                out.append("FURTHER " + show(i)); n += 1
    miss = Counter()
    n = 0
    for i, f in enumerate(fams):
        if label(f) == "ordinary" and eh[i] > tol:
            miss[("loss" if any(a["trade"] < 0 for a in f["adults"]) else "noloss", "noreport" if any(a["report"] is None and a["pay"] for a in f["adults"]) else "report")] += 1
            if n < 6 and not any(a["trade"] < 0 for a in f["adults"]):
                out.append("MISMATCH " + show(i)); n += 1
    out.append("ordinary not exact: " + str(dict(miss)))
    j = int(np.argmax(main - here)); out.append("largest fall " + show(j))
    j = int(np.argmax(here - main)); out.append("largest rise " + show(j))
    j = int(np.argmax(em - eh)); out.append("largest nearer " + show(j))
    pytest.fail("\n".join(out), pytrace=False)


def test_named():
    base = dict(age=40, pay=16000.0, hours=35, trade=0.0, pension=0.0, report=300.0, tax=300.0)
    def fam(council=M, year=2026, benefit=None, flag=False, nd=None, extra=None, kind="single", **a):
        ad = [dict(base, **a)]
        ad[0]["tax"] = ad[0]["report"]
        return dict(year=year, council=council, kind=kind, special=None, kids=0, adults=ad, nd=nd, benefit=benefit, flag=flag, care=0.0, extra=extra or {})
    son = dict(age=22, pay=20000.0, hours=37)
    cases = {
        "plain": fam(), "pip no flag M": fam(benefit="pip"), "pip no flag N23": fam(N, 2023, "pip"), "pip no flag K": fam(K, benefit="pip"),
        "dla no flag M": fam(benefit="dla"), "dla no flag K": fam(K, benefit="dla"), "sda no flag M": fam(benefit="sda", pay=13500.0, report=50.0), "sda flag M": fam(benefit="sda", flag=True, pay=13500.0, report=50.0), "son nowork M25": fam(M, 2025, nd=dict(son, pay=0.0, hours=0), pay=13500.0, report=100.0),
        "blind no flag M": fam(benefit="blind"), "blind no flag K 20h": fam(K, benefit="blind", hours=20),
        "pip flag M": fam(benefit="pip", flag=True),
        "son M25": fam(M, 2025, nd=son, pay=13500.0, report=100.0), "son K25": fam(K, 2025, nd=son, pay=13500.0, report=100.0), "son 32k K25": fam(K, 2025, nd=dict(son, pay=32000.0), pay=13500.0, report=100.0),
        "son M26": fam(M, 2026, nd=son, pay=13500.0, report=100.0), "son K26": fam(K, 2026, nd=son, pay=13500.0, report=100.0),
        "expenses 1000 M": fam(extra={"employment_expenses": 1000.0}),
        "ssmg 500 M": fam(extra={"ssmg": 500.0}),
        "mobility only M no flag": fam(extra={"pip_m_category": "STANDARD"}),
        "afip M no flag": fam(extra={"armed_forces_independence_payment": 9000.0}),
        "flag only M": fam(extra={"is_disabled_for_benefits": True}),
        "pip+flag no LCWRA entry M": fam(extra={"is_disabled_for_benefits": True, "pip_dl_category": "STANDARD"}),
    }
    out = ["case | main(no report) here(report) hand"]
    for name, f in cases.items():
        a, ni = simulate([f], True)
        b, _ = simulate([f], False)
        out.append(f"{name} | {b[0]:.2f} {a[0]:.2f} {scheme(f, ni[0], SDA[0]):.2f}")
    pytest.fail("\n".join(out), pytrace=False)


def described(council, year, people, families=None, **home):
    families = families or [list(people)]
    unit = {"would_claim_uc": {year: False}, "would_claim_council_tax_reduction": {year: True}, "is_married": {year: False}}
    sim = Simulation(situation={
        "people": {n: {k: {year: v} for k, v in p.items()} for n, p in people.items()},
        "benunits": {str(i): {"members": m, **unit} for i, m in enumerate(families)},
        "households": {"home": {"members": list(people), "region": {year: "LONDON"}, "local_authority": {year: council}, "council_tax": {year: CT}}},
    })
    return float(sim.calculate("council_tax_reduction", year)[0])


def test_description():
    def one(**k):
        return {"a": dict(age=40, **k)}
    flag = dict(is_disabled_for_benefits=True, uc_limited_capability_for_WRA=False)
    rows = [
        ("17570/1500 20h -> 58.48", M, 2026, one(employment_income=17570, employment_income_tax_paid=1500, weekly_hours=20)),
        ("same 30h -> 236.32", M, 2026, one(employment_income=17570, employment_income_tax_paid=1500, weekly_hours=30)),
        ("lone 22570/0 -> 138.27 v 538.27", M, 2026, {**one(employment_income=22570, employment_income_tax_paid=0, weekly_hours=20), "k": dict(age=5)}),
        ("IB 10600 flag M fall 1330.64", M, 2026, one(employment_income=10600, employment_income_tax_paid=0, incapacity_benefit_reported=5000, weekly_hours=12, **flag)),
        ("IB 10600 flag N fall 1502.73", N, 2026, one(employment_income=10600, employment_income_tax_paid=0, incapacity_benefit_reported=5000, weekly_hours=12, **flag)),
        ("IB 10580 flag M max", M, 2026, one(employment_income=10580, employment_income_tax_paid=0, incapacity_benefit_reported=5000, weekly_hours=12, **flag)),
        ("IB 10580 flag N max", N, 2026, one(employment_income=10580, employment_income_tax_paid=0, incapacity_benefit_reported=5000, weekly_hours=12, **flag)),
        ("IB 10600 noflag M fall 1946.80", M, 2026, one(employment_income=10600, employment_income_tax_paid=0, incapacity_benefit_reported=5000, weekly_hours=12)),
        ("IB 10600 noflag N fall 1494.88", N, 2026, one(employment_income=10600, employment_income_tax_paid=0, incapacity_benefit_reported=5000, weekly_hours=12)),
        ("IB 13000/300 20h noflag M", M, 2026, one(employment_income=13000, employment_income_tax_paid=300, incapacity_benefit_reported=5000, weekly_hours=20)),
        ("IB 13000/300 20h flag M", M, 2026, one(employment_income=13000, employment_income_tax_paid=300, incapacity_benefit_reported=5000, weekly_hours=20, **flag)),
        ("K23 lone 12217/1441 care 6705 1394.19", K, 2023, {**one(employment_income=12217, employment_income_tax_paid=1441, weekly_hours=16), "k": dict(age=5, childcare_expenses=6705)}),
        ("W 14570/300 338.48", "WESTMINSTER", 2026, one(employment_income=14570, employment_income_tax_paid=300, weekly_hours=35)),
        ("M care 9100 538.27", M, 2026, {**one(employment_income=22570, employment_income_tax_paid=1500, weekly_hours=20), "k": dict(age=5, childcare_expenses=9100)}),
        ("K pip flag 16000/100 1879.76", K, 2026, one(employment_income=16000, employment_income_tax_paid=100, weekly_hours=35, pip_dl_category="STANDARD", **flag)),
        ("M LCWRA 16000/100 362.40", M, 2026, one(employment_income=16000, employment_income_tax_paid=100, weekly_hours=35, uc_limited_capability_for_WRA=True)),
        ("M 11000 loss 1000 rep0 1192.48", M, 2026, one(employment_income=11000, employment_income_tax_paid=0, self_employment_income=-1000, weekly_hours=20)),
        ("M 14000 loss 950 785 572.36 v 662.56", M, 2026, one(employment_income=14000, employment_income_tax_paid=785, self_employment_income=-950, weekly_hours=20)),
        ("M mobility couple partner, 20000/600 25h", M, 2026, {**one(employment_income=20000, employment_income_tax_paid=600, weekly_hours=25), "b": dict(age=42, pip_m_category="ENHANCED")}),
        ("M blind partner, 20000/600 25h", M, 2026, {**one(employment_income=20000, employment_income_tax_paid=600, weekly_hours=25), "b": dict(age=42, is_blind=True)}),
    ]
    out = ["description | value"]
    for name, council, year, people in rows:
        out.append(f"{name} | {described(council, year, people):.2f}")
    out.append(f"3350 example | {described(M, 2026, {'a': dict(age=40, employment_income_before_lsr=11000), 'b': dict(age=30, employment_income=0)}, [['a'], ['b']]):.2f}")
    pytest.fail("\n".join(out), pytrace=False)
