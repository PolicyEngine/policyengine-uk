"""Throwaway: made-up homes on main and on this tree, with premiums worked from the paragraphs."""
import itertools, json, os, random, subprocess, sys, tempfile
from collections import Counter
from pathlib import Path

BASE = "6c0385914294ec17b1383a657db6980a1acd464f"
ROOT = Path(__file__).resolve().parents[2]
WORKER = r'''
import json, sys
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
assert policyengine_uk.__file__.startswith(sys.argv[3]), policyengine_uk.__file__
NEW = {"disability_benefit_stopped_by_hospital_stay", "carer_benefit_for_caring_for_this_person"}
strip = NEW if sys.argv[4] == "main" else set()
out = []
for year, homes in json.load(open(sys.argv[1])):
    sit = {"people": {}, "benunits": {}, "households": {}}
    for h, home in enumerate(homes):
        members = []
        for f, fam in enumerate(home["families"]):
            names = []
            for i, p in enumerate(fam):
                n = f"p{h}_{f}_{i}"; names.append(n)
                sit["people"][n] = {k: {year: v} for k, v in p.items() if k not in strip}
            sit["benunits"][f"b{h}_{f}"] = {"members": names, "would_claim_uc": {year: False}}
            members += names
        sit["households"][f"h{h}"] = {"members": members, "tenure_type": {year: "OWNED_OUTRIGHT"}, "council_tax": {year: 2000}, "savings": {year: 0}, **{k: {year: v} for k, v in home["home"].items()}}
    sim = Simulation(situation=sit)
    first, k = [], 0
    for home in homes: first.append(k); k += len(home["families"])
    g = lambda v, e: np.asarray(sim.calculate(v, year, map_to=e), dtype=float).round(2)
    out.append(dict(premium=g("council_tax_reduction_premiums", "benunit")[first].tolist(), award=g("council_tax_reduction", "household").tolist(),
        scp=g("scottish_child_payment", "household").tolist(), hb=g("housing_benefit", "household").tolist(), pc=g("pension_credit", "household").tolist(),
        qualifies=np.asarray(sim.calculate("receives_severe_disability_premium_qualifying_benefit", year)).tolist()))
json.dump(out, open(sys.argv[2], "w"))
'''

def main_tree():
    where = Path(tempfile.gettempdir()) / "main-tree"
    if not (where / "policyengine_uk").exists():
        subprocess.run(["git", "fetch", "--depth", "1", "origin", BASE], cwd=ROOT, check=True)
        subprocess.run(["git", "worktree", "add", "--detach", str(where), BASE], cwd=ROOT, check=True)
    return where

def run(tree, jobs, which):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "worker.py").write_text(WORKER); (d / "in.json").write_text(json.dumps(jobs))
        r = subprocess.run([sys.executable, str(d / "worker.py"), str(d / "in.json"), str(d / "out.json"), str(tree), which], cwd=d,
            env={**os.environ, "PYTHONPATH": str(tree)}, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-3000:]
        return json.loads((d / "out.json").read_text())

AAS = "would_receive_aa_or_dla_care_but_for_hospital_stay"
OTS = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CAS = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
KIND, CKIND = "disability_benefit_stopped_by_hospital_stay", "carer_benefit_for_caring_for_this_person"
NAMED = "is_cared_for_by_carer_benefit_recipient"
AA, STOP = {"aa_category": "HIGHER"}, {AAS: True}
SADLA = {OTS: True, KIND: "SCOTTISH_ADULT_DISABILITY_LIVING_ALLOWANCE"}
AFIP = {"armed_forces_independence_payment": 7000}
CDP = {"has_middle_or_higher_cdp_care_award": True, "age": 18, "current_education": "NOT_IN_EDUCATION", "state_pension": 0}
SINGLE = {2015: 61.85, 2016: 61.85, 2025: 82.90, 2026: 86.05}

def home(nation, *families):
    return dict(home=dict(country=nation, region="SOUTH_EAST" if nation == "ENGLAND" else nation), families=[list(f) for f in families])

def pair(a, b, pension=14000):
    return [{"age": 80, "state_pension": pension, "is_claimant_or_partner": True, **a}, {"age": 78, "state_pension": pension, "is_claimant_or_partner": True, **b}]

def show(title, lines):
    text = " | ".join(lines)
    raise AssertionError(title + "\n" + "\n".join(text[i:i + 380] for i in range(0, len(text), 380)))

def test_cases():
    one, two, none = (1,), (2,), (0,)
    cases = [("SADLA stopped", y, "SCOTLAND", AA, SADLA, 1) for y in (2025, 2026)] + [("both SADLA stopped", y, "SCOTLAND", SADLA, SADLA, 1) for y in (2025, 2026)]
    cases += [("SADLA stopped", 2025, "ENGLAND", AA, SADLA, 0), ("SADLA stopped", 2026, "ENGLAND", AA, SADLA, 1), ("SADLA stopped", 2026, "WALES", AA, SADLA, 0)]
    for y, n in itertools.product((2015, 2026), ("ENGLAND", "WALES", "SCOTLAND")):
        cases += [("AFIP suspended, AA paid", y, n, AA, {}, 0 if n == "SCOTLAND" else 1), ("AFIP suspended+carer stopped, AA paid", y, n, AA, {CAS: True}, 0 if n == "SCOTLAND" else 1),
            ("AFIP suspended, AA stopped", y, n, STOP, {}, 0 if n == "SCOTLAND" else 1), ("AFIP paid, AA paid", y, n, AA, AFIP, 2), ("AFIP paid, AA stopped", y, n, STOP, AFIP, 1), ("AFIP paid+carer stopped, AA paid", y, n, AA, {**AFIP, CAS: True}, 1)]
    for y, n in itertools.product((2022, 2026), ("SCOTLAND", "ENGLAND", "WALES")):
        s = n == "SCOTLAND"
        for who in ({}, {"is_council_tax_reduction_applicant": True}):
            lab = "named " if who else ""
            other = {"is_council_tax_reduction_applicant": False} if who else {}
            for a, l in ((AA, 2), (STOP, 1), ({**AA, CAS: True}, 1), ({**STOP, CAS: True}, 1)):
                cases.append((lab + "CDP partner 18, applicant " + ("AA " if a.get("aa_category") else "AA stopped ") + ("carer stopped" if CAS in a else ""), y, n, {**a, "age": 70, **who}, {**CDP, **other}, l if s else 0))
            cases.append((lab + "CDP partner 18 with carer stopped, applicant AA", y, n, {**AA, "age": 70, **who}, {**CDP, **other, CAS: True}, 1 if s else 0))
    jobs = [[y, [home(n, pair(a, b))]] for _, y, n, a, b, _ in cases]
    new, old = run(ROOT, jobs, "new"), run(main_tree(), jobs, "main")
    lines = []
    for (title, y, n, a, b, law), v, o in zip(cases, new, old):
        w = {2022: 69.40, **SINGLE}[y] * 52 * law
        P, Q = o["premium"][0], v["premium"][0]
        mark = "SAME" if abs(P - Q) < .02 else "NEARER" if abs(Q - w) < abs(P - w) else "FURTHER"
        mark += "" if abs(Q - w) < .02 else " NOT LAW"
        side = [k for k in ("scp", "hb", "pc") if o[k] != v[k]]
        lines.append(f"{title} {n[:3]} {y}: {P:.2f}>{Q:.2f} law {w:.2f} award {o['award'][0]:.2f}>{v['award'][0]:.2f} {mark}{' MOVES ' + str(side) if side else ''}")
    show("CASES", lines)

TYPES = {"CA": ("receives_carers_allowance", "CARERS_ALLOWANCE"), "UC": ("has_uc_award_with_carer_element", "UNIVERSAL_CREDIT_CARER_ELEMENT"), "CSP": ("receives_carer_support_payment", "CARER_SUPPORT_PAYMENT")}
def lists(t, nation, year):
    if t == "UC": return year >= (2017 if nation == "WALES" else 2016)
    if t == "CSP": return nation == "SCOTLAND" or (nation == "ENGLAND" and year >= 2025)
    return True

def premiums(facts, kinds, nation, year, named=None):
    """Every premium the paragraph can give, over who each carer at home cares for."""
    n = len(facts); carers = [i for i in range(n) if facts[i]["carer"]]
    out = set()
    options = [[j for j in range(n) if j != i and facts[j]["disabled"]] + [None] for i in carers]
    for pick in itertools.product(*options):
        got = [p for p in pick if p is not None]
        if len(got) != len(set(got)): continue
        if named is not None and set(got) != named: continue
        paid = {p for i, p in zip(carers, pick) if p is not None and lists(facts[i]["carer"], nation, year)}
        stops = [[False] if not facts[j]["stopped_carer"] else [lists(facts[j]["stated"], nation, year)] if facts[j]["stated"] else kinds for j in (0, 1)]
        for s in itertools.product(*stops):
            if any(not facts[j]["pay"] and not facts[j]["stopped"] for j in (0, 1)) or any(not f["disabled"] for f in facts[2:]): out.add(0); continue
            c = sum((j in paid) or s[j] for j in (0, 1))
            out.add(0 if c == 2 else 1 if c == 1 or any(not facts[j]["pay"] for j in (0, 1)) else 2)
    return out

def test_pairing():
    rng = random.Random(3460); C = Counter(); bad = []
    settings = [("ENGLAND", 2015), ("ENGLAND", 2026), ("WALES", 2026), ("SCOTLAND", 2016), ("SCOTLAND", 2026)]
    jobs, facts_all = [], []
    for nation, year in settings:
        homes, meta = [], []
        while len(homes) < 1200:
            facts = []
            for i in range(2 + rng.choice((0, 1, 1, 2, 2))):
                stopped = i < 2 and rng.random() < .35
                f = dict(pay=not stopped, stopped=stopped, disabled=True, carer=None, stopped_carer=i < 2 and rng.random() < .5, stated=None)
                kinds = ["CA", "UC"] + (["CSP"] if year >= 2025 else [])
                if rng.random() < (.25 if i < 2 else .6): f["carer"] = rng.choice(kinds)
                if f["stopped_carer"] and rng.random() < .5: f["stated"] = rng.choice(kinds)
                facts.append(f)
            named = None
            if rng.random() < .5:
                carers = [i for i, f in enumerate(facts) if f["carer"]]; free = set(range(len(facts))); named = set()
                for i in carers:
                    can = [j for j in free if j != i]
                    if can and rng.random() < .85: j = rng.choice(can); free.discard(j); named.add(j)
                # A benefit stated for someone with a carer in the home could mean either carer: leave those out.
                if any(facts[j]["stated"] for j in named if j < 2): continue
            people = []
            for i, f in enumerate(facts):
                p = {v[0]: False for v in TYPES.values()}
                if year < 2025: p.pop("receives_carer_support_payment")
                if f["carer"]: p[TYPES[f["carer"]][0]] = True
                p.update({AAS: True} if f["stopped"] else {"aa_category": "HIGHER"} if i < 2 else {"is_blind": True, "dla_sc_category": "HIGHER"})
                if f["stopped_carer"]: p[CAS] = True
                if f["stated"]: p[CKIND] = TYPES[f["stated"]][1]
                if named is not None: p[NAMED] = i in named
                p["age"] = [80, 78][i] if i < 2 else 40
                if i < 2: p["state_pension"] = 14000
                people.append(p)
            homes.append(home(nation, people[:2], *[[p] for p in people[2:]])); meta.append((facts, named))
        jobs.append([year, homes]); facts_all.append(meta)
    new, old = run(ROOT, jobs, "new"), run(main_tree(), jobs, "main")
    for (nation, year), meta, v, o in zip(settings, facts_all, new, old):
        tag = f"{nation[:3]}{year}"; rate = SINGLE[year] * 52
        for h, (facts, named) in enumerate(meta):
            P, Q = round(o["premium"][h] / rate, 3), round(v["premium"][h] / rate, 3)
            kind = "named" if named is not None else "unnamed"; C[f"{tag} {kind}"] += 1
            for name in ("scp", "hb", "pc"):
                if o[name][h] != v[name][h]: C[f"{name} MOVES"] += 1
            law = premiums(facts, [True], nation, year, named)
            if abs(P - Q) < .002:
                C[f"{kind} same, {'in' if Q in law else 'NOT in'} law"] += 1; continue
            C[f"{kind} moved"] += 1
            key = f"{kind} moved: main {'in' if P in law else 'out'}, now {'in' if Q in law else 'out'}" + (" (one answer)" if len(law) == 1 else "")
            C[key] += 1
            if Q not in law or (P in law and len(bad) < 12):
                bad.append(f"{tag} {kind} {P}>{Q} law {sorted(law)} named {sorted(named) if named is not None else '-'} " + " / ".join(("AA" if f["pay"] else "aa-stopped") + (" on " + f["carer"] if f["carer"] else "") + (" carer-stopped " + str(f["stated"]) if f["stopped_carer"] else "") for f in facts))
    show("PAIRING", [f"{k}={n}" for k, n in sorted(C.items())] + bad[:24])
