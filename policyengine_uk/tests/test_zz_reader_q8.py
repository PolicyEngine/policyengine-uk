import random, hashlib, itertools
from collections import Counter
import numpy as np, pytest
from policyengine_uk import Simulation

P = "council_tax_reduction_pensioner_severe_disability_premium"
SH = "pension_age_severe_disability_premium"
AA = "would_receive_aa_or_dla_care_but_for_hospital_stay"
MO = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CS = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
CF = "is_cared_for_by_carer_benefit_recipient"
DS = "disability_benefit_stopped_by_hospital_stay"
CB = "carer_benefit_for_caring_for_this_person"
RATE = {2015: 61.85, 2016: 61.85, 2017: 62.45, 2019: 65.85, 2022: 69.40, 2023: 76.40, 2024: 81.50, 2025: 82.90, 2026: 86.05}
MODERN = ["NOT_STATED", "PERSONAL_INDEPENDENCE_PAYMENT", "ADULT_DISABILITY_PAYMENT", "PENSION_AGE_DISABILITY_PAYMENT", "SCOTTISH_ADULT_DISABILITY_LIVING_ALLOWANCE"]


def law_dis(b, nation, year, partner=False):
    if b in ("AA", "DLA", "PIP", "AFIP"): return True
    if b == "ADP": return nation == "SCOTLAND" or (nation == "ENGLAND" and year >= 2023)
    if b == "CDP": return nation == "SCOTLAND" and partner
    return False

def law_care(b, nation, year):
    if b == "CA": return True
    if b == "UC": return year >= (2017 if nation == "WALES" else 2016)
    if b == "CSP": return nation == "SCOTLAND" or (nation == "ENGLAND" and year >= 2025)

def stopped_listed(m, nation, year):
    k = MODERN.index(m)
    if k < 2 or nation == "SCOTLAND": return True
    return nation == "ENGLAND" and year >= {2: 2023, 3: 2025, 4: 2026}[k]

SB = {"NOT_STATED": None, "CARERS_ALLOWANCE": "CA", "UNIVERSAL_CREDIT_CARER_ELEMENT": "UC", "CARER_SUPPORT_PAYMENT": "CSP"}

def draw(r, year, named):
    nation = r.choice(["ENGLAND", "SCOTLAND", "WALES", "WALES", "NORTHERN_IRELAND"] if r.random() < .2 else ["ENGLAND", "SCOTLAND", "WALES"])
    shape = r.choice([[2], [2, 1], [2, 1], [2, 1, 1], [2, 1, 1], [2, 2], [1, 1], [1]])
    people, units = [], []
    bens = ["AA", "DLA", "AFIP"] + (["PIP"] if nation != "SCOTLAND" or year < 2022 else []) + (["ADP"] if year >= 2022 else []) + (["CDP"] if year >= 2021 else [])
    for u, n in enumerate(shape):
        ids = []
        for k in range(n):
            main = u == 0
            age = r.choice([80, 78, 78, 67 if year > 2010 else 78, 60]) if main else r.choice([19, 25, 40, 40, 55, 81])
            if main and k == 0: age = r.choice([80, 85, 77])
            p = dict(age=age, ben=r.choice(bens) if r.random() < (.62 if main else .75) else None)
            p["blind"] = r.random() < (.15 if main else .1)
            p["aa"] = r.random() < (.22 if main else .06); p["mo"] = r.random() < (.22 if main else .06)
            p["cs"] = r.random() < (.35 if main else .08)
            p["ds"] = r.choice(MODERN) if r.random() < .6 else "NOT_STATED"
            p["cb"] = r.choice(list(SB)) if r.random() < .4 else "NOT_STATED"
            p["care"] = r.choice(["CA", "CSP", "UC"]) if r.random() < (.2 if main else .6) else None
            p["named"] = r.random() < (.5 if main else .25)
            ids.append(len(people)); people.append(p)
        units.append(ids)
    return dict(nation=nation, people=people, units=units)

def facts(p, named, have):
    f = dict(age=p["age"], state_pension=14000 if p["age"] >= 66 else 0, is_blind=p["blind"],
             receives_carers_allowance=p["care"] == "CA", receives_carer_support_payment=p["care"] == "CSP", has_uc_award_with_carer_element=p["care"] == "UC")
    b = p["ben"]
    if b == "AA": f["aa_category"] = "HIGHER"
    if b == "DLA": f["dla_sc_category"] = "MIDDLE"
    if b == "PIP": f["pip_dl_category"] = "STANDARD"
    if b == "AFIP": f["armed_forces_independence_payment"] = 5000
    if b == "ADP": f["adp_daily_living"] = 3000
    if b == "CDP": f["has_middle_or_higher_cdp_care_award"] = True
    f[AA] = p["aa"]; f[MO] = p["mo"]; f[CS] = p["cs"]
    if named: f[CF] = p["named"]
    if have: f[DS] = p["ds"]; f[CB] = p["cb"]
    return f

def build(homes, year, named, have):
    s = dict(people={}, benunits={}, households={}); keys = []
    for n, h in enumerate(homes):
        for copy in (0, 1, 2):
            base = f"h{n:04d}{copy}"
            N = len(h["people"])
            nm = {i: f"{base}{'abcdef'[i] if copy != 2 else 'abcdef'[N - 1 - i]}" for i in range(N)}
            units = h["units"] if copy == 0 or copy == 2 else [u[::-1] for u in h["units"][::-1]]
            order = [i for u in units for i in u]
            for i in order:
                s["people"][nm[i]] = {k: {year: v} for k, v in facts(h["people"][i], named, have).items()}
            for k, u in enumerate(units):
                s["benunits"][f"{base}u{k}"] = dict(members=[nm[i] for i in u], would_claim_uc={year: False}, would_claim_pc={year: False})
                if len(u) == 2:
                    for i in u: s["people"][nm[i]]["is_claimant_or_partner"] = {year: True}
                keys.append((n, copy, u))
            for i in order: s["people"][nm[i]].setdefault("is_claimant_or_partner", {year: True})
            s["households"][base] = dict(members=[nm[i] for i in order], country={year: h["nation"]}, region={year: "SOUTH_EAST" if h["nation"] == "ENGLAND" else h["nation"]},
                                         tenure_type={year: "OWNED_OUTRIGHT"}, council_tax={year: 2000}, savings={year: 0})
    return s, keys

def assignments(carers, targets):
    if not carers: yield {}; return
    c, rest = carers[0], carers[1:]
    for a in assignments(rest, targets): yield a
    for t in targets:
        if t != c:
            for a in assignments(rest, [x for x in targets if x != t]): yield {**a, t: c}

def law_rates(h, u, year, named, uc_all=False, anytype=False):
    """Every number of single rates the scheme can give, over all legal ways of matching carers; None where the hospital rules don't matter."""
    nat, ppl = h["nation"], h["people"]
    if nat == "NORTHERN_IRELAND" or len(u) != 2: return None
    care = lambda b: law_care(b, nat, 2026 if uc_all and b == "UC" else year)
    act = [ppl[i]["ben"] is not None and law_dis(ppl[i]["ben"], nat, year) for i in u]
    dee = [ppl[i]["aa"] or (ppl[i]["mo"] and stopped_listed(ppl[i]["ds"], nat, year)) for i in u]
    cdp = [nat == "SCOTLAND" and ppl[i]["ben"] == "CDP" for i in u]
    any_ = [a or d for a, d in zip(act, dee)]
    both = all(any_) or any(any_[k] and ppl[u[k]]["age"] >= 67 and cdp[1 - k] for k in (0, 1))
    stop = [ppl[i]["cs"] and (SB[ppl[i]["cb"]] is None or care(SB[ppl[i]["cb"]])) for i in u]
    needs = [d and not a for a, d in zip(act, dee)]
    if not both or not (any(needs) or any(stop)): return None
    virtue = not (all(act) or any(act[k] and ppl[u[k]]["age"] >= 67 and cdp[1 - k] for k in (0, 1)))
    for i, p in enumerate(ppl):
        if i not in u and p["age"] >= 18 and not p["blind"] and not (p["ben"] and law_dis(p["ben"], nat, year)): return {0}
    out = set()
    inhome = [i for i, p in enumerate(ppl) if p["care"]]
    if named: targets = [i for i, p in enumerate(ppl) if p["named"] and not p["cs"]]
    else: targets = [i for i, p in enumerate(ppl) if p["ben"] and not p["cs"]]
    for a in assignments(inhome, targets):
        ok = all(SB[ppl[t]["cb"]] in (None, ppl[c]["care"]) for t, c in a.items())
        if not ok and not anytype: continue
        cared = []
        for k, i in enumerate(u):
            got = stop[k]
            if i in a: got |= care(ppl[a[i]]["care"]) and (SB[ppl[i]["cb"]] is None or care(SB[ppl[i]["cb"]]))
            elif named and i in targets: got |= SB[ppl[i]["cb"]] is None or care(SB[ppl[i]["cb"]])
            cared.append(bool(got))
        out.add(0 if all(cared) else (1 if virtue or any(cared) else 2))
    return out

def show(h, u):
    def one(i):
        p = h["people"][i]
        return f"{p['age']}{p['ben'] or '-'}" + "".join(t for t, k in (("b", "blind"), ("H", "aa"), ("M", "mo"), ("C", "cs"), ("n", "named")) if p[k]) + (f"/{p['care']}" if p["care"] else "") + (f"~{p['ds'][:3]}" if p["mo"] else "") + (f"~{SB[p['cb']]}" if p["cb"] != "NOT_STATED" else "")
    return h["nation"][0] + ":" + "|".join(("*" if v == u else "") + "+".join(one(i) for i in v) for v in h["units"])


def reason(h, u, year, named):
    nat, ppl = h["nation"], h["people"]
    for i, p in enumerate(ppl):
        if i not in u and p["age"] >= 18 and not p["blind"] and p["ben"] and not law_dis(p["ben"], nat, year): return "resident's payment unlisted"
    if any(ppl[i]["cs"] for i in u): return "carer stopped"
    return "other"


def matchings(h, u, named):
    ppl = h["people"]
    inhome = [i for i, p in enumerate(ppl) if p["care"]]
    targets = [i for i, p in enumerate(ppl) if (p["named"] if named else p["ben"]) and not p["cs"]]
    return [a for a in assignments(inhome, targets) if all(SB[ppl[t]["cb"]] in (None, ppl[c]["care"]) for t, c in a.items())]

def full_search(h, u, year, named):
    """Rates over the best matchings only: most stated types first, then most people."""
    nat, ppl = h["nation"], h["people"]
    F = law_rates(h, u, year, named)
    if F is None or F == {0}: return F
    care = lambda b: law_care(b, nat, year)
    act = [ppl[i]["ben"] is not None and law_dis(ppl[i]["ben"], nat, year) for i in u]
    cdp = [nat == "SCOTLAND" and ppl[i]["ben"] == "CDP" for i in u]
    virtue = not (all(act) or any(act[k] and ppl[u[k]]["age"] >= 67 and cdp[1 - k] for k in (0, 1)))
    ms = matchings(h, u, named)
    sc = lambda a: (sum(ppl[t]["cb"] != "NOT_STATED" for t in a), len(a))
    top = max(map(sc, ms)); out = set()
    for a in ms:
        if sc(a) != top: continue
        cared = []
        for i in u:
            p = ppl[i]; st = SB[p["cb"]]
            got = p["cs"] and (st is None or care(st))
            if i in a: got |= care(ppl[a[i]]["care"])
            elif named and p["named"] and not p["cs"]: got |= st is None or care(st)
            cared.append(bool(got))
        out.add(0 if all(cared) else (1 if virtue or any(cared) else 2))
    return out

def draw2(r, year, kind):
    h = draw(r, year, True)
    while len(h["units"]) < 2 or len(h["units"][0]) != 2 or len(h["people"]) < 4: h = draw(r, year, True)
    for i, p in enumerate(h["people"]):
        res = i > 1
        if res and p["age"] > 70: p["age"] = 45
        p["ben"] = p["ben"] or r.choice(["AA", "DLA", "AA", None]) if not res else (p["ben"] or "DLA")
        if res: p["care"] = r.choice(["CA", "CSP", "UC"])
        if not res:
            if kind == "two patients": p["cs"] = r.random() < .6; p["aa"] = True
            if kind == "no match": p["cs"] = r.random() < .3; p["cb"] = "CARER_SUPPORT_PAYMENT" if r.random() < .5 else "UNIVERSAL_CREDIT_CARER_ELEMENT"
        elif kind == "no match": p["care"] = "CA"
        if kind == "no match" and not res: p["care"] = None
        if kind == "no match" and res: p["named"] = False
    return h

@pytest.mark.parametrize("kind", ["two patients", "no match"])
@pytest.mark.parametrize("named", [True, False])
@pytest.mark.parametrize("year", [2019, 2024, 2026])
def test_two(kind, named, year):
    r = random.Random(year * 7 + named + 50 * (kind == "no match"))
    homes = [draw2(r, year, kind) for _ in range(300)]
    s, keys = build(homes, year, named, True)
    sim = Simulation(situation=s); w = RATE[year] * 52
    a_, b_, pens = (np.asarray(sim.calculate(v, year), dtype=float) for v in (SH, P, "council_tax_reduction_pensioner"))
    c, ex, seen, m = Counter(), {}, {}, Counter()
    for j, (n, copy, u) in enumerate(keys):
        a, b, h = round(a_[j] / w, 2), round(b_[j] / w, 2), homes[n]
        seen[(n, copy, tuple(sorted(u)))] = (a, b)
        if not pens[j] or tuple(sorted(u)) != (0, 1): continue
        F, B = law_rates(h, u, year, named), full_search(h, u, year, named)
        m["homes"] += 1; m["rules bite"] += F is not None
        m["nobody matchable"] += matchings(h, u, named) == [{}]
        ok = b in ({a} if F is None else F); best = b in ({a} if B is None else B)
        m["in best matching" if best else "outside best"] += 1
        if a > b: c[f"{a:g}>{b:g} {reason(h, u, year, named)}{'' if B is None or b == max(B) else ' (tie)'}"] += 1
        if a < b: c[f"{a:g}>{b:g}"] += 1
        if not best and copy == 0 and len(ex) < 6: ex[("legal " if ok else "NOT LEGAL ") + show(h, u)] = f"{a:g}>{b:g} all{F} best{B}"
    o = [sum(seen[(n, 0, u)] != seen[(n, k, u)] for (n, cp, u) in seen if cp == 0) for k in (1, 2)]
    e = next((show(homes[n], list(u)) + str((seen[(n, 0, u)], seen[(n, 2, u)])) for (n, cp, u) in seen if cp == 0 and seen[(n, 0, u)] != seen[(n, 2, u)]), "")
    pytest.fail(f"{kind} {year}{'N' if named else 'U'} order={o[0]} rename={o[1]} {dict(m)} {dict(sorted(c.items()))}\n  EX " + "\n  ".join(f"{k} {v}" for k, v in ex.items()) + f"\n  RN {e}", pytrace=False)

def test_uc_years():
    L = []
    for nat, y in (("ENGLAND", 2015), ("ENGLAND", 2016), ("SCOTLAND", 2015), ("WALES", 2015), ("WALES", 2016), ("WALES", 2017)):
        for sp in (14000, 11000):
            w = {"receives_carers_allowance": False, "receives_carer_support_payment": False, "has_uc_award_with_carer_element": False, "state_pension": sp, "aa_category": "HIGHER"}
            ppl = {"a": {**w, "age": 80, CS: True, CB: "CARERS_ALLOWANCE"}, "b": {**w, "age": 78}, "c": {**w, "age": 40, "state_pension": 0, "aa_category": "NONE", "dla_sc_category": "HIGHER", "has_uc_award_with_carer_element": True}}
            s = dict(people={k: {a: {y: v} for a, v in q.items()} for k, q in ppl.items()}, benunits={"u": dict(members=["a", "b"]), "v": dict(members=["c"], would_claim_uc={y: False})},
                     households={"h": dict(members=["a", "b", "c"], country={y: nat}, region={y: "SOUTH_EAST" if nat == "ENGLAND" else nat}, tenure_type={y: "OWNED_OUTRIGHT"}, council_tax={y: 2000}, savings={y: 0})})
            sim = Simulation(situation=s); old = Simulation(situation=s); old.set_input(P, y, sim.calculate(SH, y))
            L.append(f"{nat[0]}{y} sp{sp} premium {sim.calculate(SH, y)[0]:.2f}>{sim.calculate(P, y)[0]:.2f} ctr {old.calculate('council_tax_reduction', y)[0]:.2f}>{sim.calculate('council_tax_reduction', y)[0]:.2f}")
    pytest.fail("\n".join(L), pytrace=False)
