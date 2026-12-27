"""Throwaway: made-up homes on main and on this tree, with premiums worked from the paragraphs."""
import itertools, json, os, random, subprocess, sys, tempfile
from collections import Counter
from pathlib import Path

BASE = "6c0385914294ec17b1383a657db6980a1acd464f"
BUNDLE = "00ae7a88ef86a099b5488f34fc2e1776a07a1969"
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
    out.append(dict(premium=g("pension_age_severe_disability_premium" if strip else "council_tax_reduction_pensioner_severe_disability_premium", "benunit")[first].tolist(), award=g("council_tax_reduction", "household").tolist(),
        scp=g("scottish_child_payment", "household").tolist(), hb=g("housing_benefit", "household").tolist(), pc=g("pension_credit", "household").tolist(),
        qualifies=np.asarray(sim.calculate("receives_severe_disability_premium_qualifying_benefit", year)).tolist()))
json.dump(out, open(sys.argv[2], "w"))
'''

def tree(sha):
    where = Path(tempfile.gettempdir()) / ("tree-" + sha[:8])
    if not (where / "policyengine_uk").exists():
        subprocess.run(["git", "fetch", "--depth", "1", "origin", sha], cwd=ROOT, check=True)
        subprocess.run(["git", "worktree", "add", "--detach", str(where), sha], cwd=ROOT, check=True)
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

TYPES = {"CA": ("receives_carers_allowance", "CARERS_ALLOWANCE"), "UC": ("has_uc_award_with_carer_element", "UNIVERSAL_CREDIT_CARER_ELEMENT"), "CSP": ("receives_carer_support_payment", "CARER_SUPPORT_PAYMENT")}
def lists(t, nation, year):
    if t == "UC": return year >= (2017 if nation == "WALES" else 2016)
    if t == "CSP": return nation == "SCOTLAND" or (nation == "ENGLAND" and year >= 2025)
    return True

def can_have(f):
    """CA and the carer element need the person's own benefit to be payable (SSCBA s.70(2)), and
    a carer who stopped only because of the stay leaves nobody else paid for that person."""
    return f["pay"] and not f["stopped_carer"]

def premiums(facts, kinds, nation, year, named=None):
    """Every premium the paragraph can give, over who each carer at home cares for.
    Where people are named, one of them can have a carer who lives elsewhere, on a listed benefit."""
    n = len(facts); carers = [i for i in range(n) if facts[i]["carer"]]; out = set()
    options = [[j for j in range(n) if j != i and can_have(facts[j])] + [None] for i in carers]
    for pick in itertools.product(*options):
        got = [p for p in pick if p is not None]
        if len(got) != len(set(got)) or (named is not None and set(got) - named): continue
        paid = {p for i, p in zip(carers, pick) if p is not None and lists(facts[i]["carer"], nation, year)}
        if named is not None: paid |= named - set(got)
        stops = [[False] if not facts[j]["stopped_carer"] else [lists(facts[j]["stated"], nation, year)] if facts[j]["stated"] else kinds for j in (0, 1)]
        for t in itertools.product(*stops):
            c = sum((j in paid) or t[j] for j in (0, 1))
            out.add(0 if c == 2 else 1 if c == 1 or any(not facts[j]["pay"] for j in (0, 1)) else 2)
    return out

def test_pairing():
    rng = random.Random(3460); C = Counter(); bad = []; pat = Counter(); ex = {}; ex2 = {}
    settings = [(n, y, w) for n, y in (("ENGLAND", 2015), ("ENGLAND", 2026), ("WALES", 2026), ("SCOTLAND", 2016), ("SCOTLAND", 2026)) for w in (False, True)]
    jobs, facts_all = [], []
    for nation, year, naming in settings:
        homes, meta = [], []
        while len(homes) < 800:
            facts = []
            for i in range(2 + rng.choice((0, 1, 1, 2, 2))):
                stopped = i < 2 and rng.random() < .35
                f = dict(pay=not stopped, stopped=stopped, disabled=True, carer=None, stopped_carer=i < 2 and rng.random() < .5, stated=None)
                kinds = ["CA", "UC"] + (["CSP"] if year >= 2025 else [])
                if rng.random() < (.25 if i < 2 else .6): f["carer"] = rng.choice(kinds)
                if f["stopped_carer"] and rng.random() < .5: f["stated"] = rng.choice(kinds)
                facts.append(f)
            named = None
            if naming:
                carers = [i for i, f in enumerate(facts) if f["carer"]]; free = {j for j, f in enumerate(facts) if can_have(f)}; named = set()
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
    new, old, rep = run(tree(BUNDLE), jobs, "new"), run(tree(BASE), jobs, "main"), run(ROOT, jobs, "new")
    show3 = []
    for (nation, year, naming), meta, v, o, r in zip(settings, facts_all, new, old, rep):
        tag = f"{nation[:3]}{year}"; rate = SINGLE[year] * 52
        for h, (facts, named) in enumerate(meta):
            P, Q, R = (round(x["premium"][h] / rate, 3) for x in (o, v, r))
            law = premiums(facts, [True], nation, year, named)
            k = "named" if naming else "unnamed"
            C[f"{k}: main {'in' if P in law else 'out'}, bundle {'in' if Q in law else 'out'}, repaired {'in' if R in law else 'out'}, answers {len(law)}, {P}>{Q}>{R}"] += 1
            if Q != R or (P in law and Q in law and P != Q):
                def word(f): return ("AA" if f["pay"] else "stay") + ("+" + f["carer"] if f["carer"] else "") + ("+carerstop" + ("" if not f["stated"] else ":" + f["stated"]) if f["stopped_carer"] else "")
                key = f"{tag} {k} {P}>{Q}>{R} law {sorted(law)}"; pat[key] += 1
                ex.setdefault(key, []).append(f"[{' / '.join(map(word, facts))}]" + (f" named {sorted(named)}" if named is not None else ""))
    show("PAIRING3", [f"{k}={n}" for k, n in sorted(C.items())] + [f"{k} n={n}: {sorted(set(ex[k]), key=len)[:6]}" for k, n in sorted(pat.items())])

def test_text():
    CS = {**AA, CAS: True}; U = {CKIND: "UNIVERSAL_CREDIT_CARER_ELEMENT"}; K = {CKIND: "CARERS_ALLOWANCE"}
    dis = {"age": 40, "dla_sc_category": "HIGHER"}
    def H(nation, ct, pension, ages, a, b, *res):
        x = home(nation, pair(a, b, pension), *[[r] for r in res]); x["home"]["council_tax"] = ct
        for p, g in zip(x["families"][0], ages): p["age"] = g
        return x
    rows = []
    for ages in ((80, 79), (75, 74)):
        t = f" ages {ages}"
        rows += [("E15 one stopped" + t, 2015, H("ENGLAND", 2000, 13000, ages, AA, CS)), ("E15 one stopped UC" + t, 2015, H("ENGLAND", 2000, 13000, ages, AA, {**CS, **U})),
            ("E15 both stopped" + t, 2015, H("ENGLAND", 2000, 11400, ages, CS, CS)), ("E15 both stopped UC" + t, 2015, H("ENGLAND", 2000, 11400, ages, {**CS, **U}, {**CS, **U})),
            ("W26 both stopped" + t, 2026, H("WALES", 3000, 16000, ages, CS, CS)), ("W26 both stopped CSP" + t, 2026, H("WALES", 3000, 16000, ages, {**CS, CKIND: "CARER_SUPPORT_PAYMENT"}, {**CS, CKIND: "CARER_SUPPORT_PAYMENT"})),
            ("W26 benefit stopped" + t, 2026, H("WALES", 3000, 16000, ages, AA, {OTS: True})), ("W26 ADP stopped" + t, 2026, H("WALES", 3000, 16000, ages, AA, {OTS: True, KIND: "ADULT_DISABILITY_PAYMENT"})),
            ("E26 resident on CA" + t, 2026, H("ENGLAND", 3000, 16000, ages, AA, CS, {"age": 40, "pip_dl_category": "ENHANCED", "receives_carers_allowance": True}))]
        for name, x in (("unstated", {}), ("UC", U), ("CA", K)):
            n = {NAMED: False}
            rows.append((f"E15 two residents {name}" + t, 2015, H("ENGLAND", 2000, 11400, ages, {**AA, NAMED: True, **x}, {AAS: True, CAS: True, **n}, {**dis, **n, "receives_carers_allowance": True}, {**dis, **n, "has_uc_award_with_carer_element": True})))
        n = {NAMED: False}
        rows.append(("E26 resident on CA not named" + t, 2026, H("ENGLAND", 3000, 16000, ages, {**AA, **n}, {**CS, **n}, {"age": 40, "pip_dl_category": "ENHANCED", "receives_carers_allowance": True, **n})))
        rows.append(("E15 one resident UC, partner named" + t, 2015, H("ENGLAND", 2000, 11400, ages, {**AA, NAMED: True}, {AAS: True, CAS: True, **n}, {**dis, **n, "has_uc_award_with_carer_element": True})))
    jobs = [[y, [x]] for _, y, x in rows]
    res = [run(tree(BASE), jobs, "main"), run(tree(BUNDLE), jobs, "new"), run(ROOT, jobs, "new")]
    show("TEXT", [name + ": " + " > ".join(f"{r[i]['premium'][0]:.2f}/{r[i]['award'][0]:.2f}" for r in res) for i, (name, _, _) in enumerate(rows)])
