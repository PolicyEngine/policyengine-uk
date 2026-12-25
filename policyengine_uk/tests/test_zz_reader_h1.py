"""Throwaway reader's table. Not for merging."""
import base64, json, lzma, random
import numpy as np, pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation
from policyengine_uk.system import system

NEW = "income_support_severe_disability_premium" in system.variables
IS_, HB_ = "income_support_severe_disability_premium", "housing_benefit_severe_disability_premium_before_hospital_rules"

def sim(homes, year, **kw):
    s = {"people": {}, "benunits": {}, "households": {}}
    d = lambda x: {k: {year: v} for k, v in x.items()}
    for h, (fams, hh) in enumerate(homes):
        ev = []
        for f, (ppl, inp) in enumerate(fams):
            m = [f"p{h}_{f}_{i}" for i in range(len(ppl))]
            for n, p in zip(m, ppl): s["people"][n] = d(p)
            ev += m; s["benunits"][f"b{h}_{f}"] = {"members": m, **d(inp)}
        s["households"][f"h{h}"] = {"members": ev, **d(hh)}
    return Simulation(situation=s, **kw)

def draw_unit(r, kind):
    """kind: head, payer, idle"""
    out = []
    old = r.random() < 0.3 if kind == "head" else r.random() < 0.12
    a = r.choice([66, 70, 78, 85]) if old else (r.choice([18, 19, 30, 44, 60]) if kind != "head" else r.choice([25, 40, 45, 60]))
    dis = lambda: r.choice([{}, {"aa_category": "HIGHER"} if old else {"pip_dl_category": r.choice(["STANDARD", "ENHANCED"])}, {"is_blind": True}])
    p = dict(age=a, **(dis() if kind != "head" or r.random() < .3 else ({"aa_category": "LOWER"} if old else {"pip_dl_category": "STANDARD"})))
    out.append(p)
    if r.random() < 0.35 and a > 19: out.append(dict(age=a - 1, **dis()))
    if r.random() < 0.3 and a > 24 and not old: out.append(dict(age=r.choice([0, 3, 10, 17])))
    if r.random() < 0.15 and a >= 44 and len(out) == 1: out.append(dict(age=19))
    if kind == "payer":
        p["rent_paid_as_lodger" if r.random() < .7 else "rent_paid_as_boarder"] = r.choice([0.01, 1, 1040, 5200])
        if r.random() < .25: p["householder_rent_agreement_type"] = r.choice(["COMMERCIAL", "NON_COMMERCIAL"])
        if r.random() < .25: p["householder_relationship"] = r.choice(["CLOSE_RELATIVE", "NOT_CLOSE_RELATIVE"])
        kids = [x for x in out if x["age"] < 16]
        if kids and r.random() < .3: kids[0]["householder_relationship"] = "PARENT"
    return out

def draw_home(r, extra=False):
    head = draw_unit(r, "head"); head[0]["is_household_head"] = True
    fams = [(head, {})]
    for _ in range(r.choice([0, 1, 1, 1, 2])): fams.append((draw_unit(r, "payer"), {}))
    if r.random() < .25: fams.append((draw_unit(r, "idle"), {}))
    hh = {"country": r.choice(["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])}
    if extra:
        if r.random() < .06: hh["country"] = "UNKNOWN"
        for ppl, inp in fams:
            if r.random() < .5: ppl[0]["employment_income"] = r.choice([0, -500, 3000, 9000])
            if r.random() < .5: ppl[0]["is_disabled_for_benefits"] = True
            if r.random() < .1 and len(ppl) > 1 and ppl[1]["age"] > 19:
                ppl[1]["would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"] = True
            ppl[0]["housing_benefit_reported"] = 1000
            if any(x["age"] < 5 for x in ppl): ppl[0]["income_support_reported"] = 1000; ppl[0]["employment_income"] = 0
            inp["would_claim_uc"] = False
        hh["rent"] = r.choice([0, 6000, 9000]); hh["council_tax"] = 1200
        hh["tenure_type"] = r.choice(["RENT_PRIVATELY", "RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"])
        if len(fams) > 1 and r.random() < .12: fams[-1][1]["liable_for_share_of_household_rent"] = True
        if len(fams) > 1 and r.random() < .12: fams[-1][1]["non_dependant_normally_resides_with"] = r.choice(["HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"])
    return fams, hh

# ---- the law by hand
def q(p): return "pip_dl_category" in p or "aa_category" in p
def adults(u): return [p for i, p in enumerate(u) if i == 0 or (i == 1 and p["age"] >= 20)]
def paid(p): return p.get("rent_paid_as_lodger", 0) + p.get("rent_paid_as_boarder", 0) > 0
def terms(u):
    nc = any(p.get("householder_rent_agreement_type") == "NON_COMMERCIAL" for p in adults(u))
    close = any(p.get("householder_relationship") == "CLOSE_RELATIVE" for p in adults(u))
    par = any(p["age"] < 16 and p.get("householder_relationship") == "PARENT" for p in u)
    return any(paid(p) for p in adults(u)), nc, close, par
def law(home, i, benefit):
    fams = [f[0] for f in home[0]]; me = fams[i]; ad = adults(me)
    n = sum(map(q, ad))
    rates = (2 if n == 2 else 1 if n == 1 and any(p.get("is_blind") and not q(p) for p in ad) else 0) if len(ad) == 2 else n
    counts = lambda p: p["age"] >= 18 and not q(p) and not p.get("is_blind")
    if any(counts(p) for p in me if not any(p is a for a in ad)): return 0
    pays, nc, close, par = terms(me)
    for j, u in enumerate(fams):
        if j == i: continue
        up, un, uc, upar = terms(u)
        for p in u:
            if not counts(p): continue
            isad = any(p is a for a in adults(u))
            if benefit == "IS":
                if i == 0 and up and not un and not uc: continue          # 3(2A)(a),(c)
                if i and j == 0 and pays and not nc and not close: continue  # 3(2A)(b),(c)
                if i and j and pays and up and isad: continue             # 3(4)
            else:
                ok, uok = pays and not (nc or close or par), up and not (un or uc or upar)
                if i == 0 and uok and isad: continue                      # 3(2)(e)(i), 8(1)(b)
                if i and j == 0 and ok: continue                          # 3(2)(e)(ii),(iii)
                if i and j and ok and uok and isad: continue              # 3(4), 9(1)
            return 0
    return rates

def test_law():
    r = random.Random(3272); homes = [draw_home(r) for _ in range(900)]
    homes = [x for x in homes if x[1]['country'] != 'NORTHERN_IRELAND']
    lines = [f"new={NEW}"]
    for year in (2015, 2025):
        s = sim(homes, year); p = system.parameters(f"{year}-06-01").gov.dwp.disability_premia
        rate = {0: 0, 1: 52 * p.severe_single, 2: 52 * p.severe_couple}
        for b, v in (("IS", IS_), ("HB", HB_)):
            got = s.calculate(v if NEW else "severe_disability_premium", year); got = np.asarray(got); k = 0; bad = []; n = pos = 0
            for h, home in enumerate(homes):
                for i in range(len(home[0])):
                    e = rate[law(home, i, b)]; n += 1; pos += e > 0
                    if abs(got[k] - e) > .02: bad.append((h, i, round(float(got[k]), 2), round(e, 2)))
                    k += 1
            hi = sum(x[2] > x[3] for x in bad)
            lines.append(f"ZL {year} {b}: units {n}, due {pos}, wrong {len(bad)} (too high {hi}, too low {len(bad)-hi})")
            if NEW:
                bad.sort(key=lambda x: len(json.dumps(homes[x[0]])))
                for x in bad[:6]: lines.append(f"ZX {b} {x} " + json.dumps(homes[x[0]][0]).replace('"', "")[:330])
    pytest.fail("\n".join(lines), pytrace=False)

