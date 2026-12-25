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
    bens = ["AA", "PIP", "DLA", "AFIP"] + (["ADP"] if year >= 2022 else []) + (["CDP"] if year >= 2021 else [])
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

def law_rates(h, u, year, named, uc_all=False):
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
        if not ok: continue
        cared = []
        for k, i in enumerate(u):
            got = stop[k]
            if i in a: got |= care(ppl[a[i]]["care"])
            elif named and i in targets: got |= SB[ppl[i]["cb"]] is None or care(SB[ppl[i]["cb"]])
            cared.append(bool(got))
        out.add(0 if all(cared) else (1 if virtue or any(cared) else 2))
    return out

def show(h, u):
    def one(i):
        p = h["people"][i]
        return f"{p['age']}{p['ben'] or '-'}" + "".join(t for t, k in (("b", "blind"), ("H", "aa"), ("M", "mo"), ("C", "cs"), ("n", "named")) if p[k]) + (f"/{p['care']}" if p["care"] else "") + (f"~{p['ds'][:3]}" if p["mo"] else "") + (f"~{SB[p['cb']]}" if p["cb"] != "NOT_STATED" else "")
    return h["nation"][0] + ":" + "|".join(("*" if v == u else "") + "+".join(one(i) for i in v) for v in h["units"])

CASES = [(y, n) for y in (2015, 2016, 2019, 2022, 2023, 2025, 2026) for n in (False, True)]

@pytest.mark.parametrize("year,named", CASES)
def test_drawn(year, named):
    r = random.Random(year * 2 + named)
    homes = [draw(r, year, named) for _ in range(170)]
    probe = Simulation(situation=dict(people={"a": {"age": {year: 40}}}))
    have = P in probe.tax_benefit_system.variables
    s, keys = build(homes, year, named, have)
    sim = Simulation(situation=s)
    get = lambda v, x=sim: np.asarray(x.calculate(v, year), dtype=float)
    shared, prem, pens = get(SH), get("council_tax_reduction_premiums"), get("council_tax_reduction_pensioner")
    hb, pc, ctr, cf = get("benefits_premiums"), get("severe_disability_minimum_guarantee_addition"), get("council_tax_reduction"), get(CF)
    if have:
        new = get(P)
        old = Simulation(situation=s); old.set_input(P, year, shared); ctr0 = get("council_tax_reduction", old); prem0 = get("council_tax_reduction_premiums", old)
    else: new, ctr0, prem0 = shared, ctr, prem
    dig = lambda x: hashlib.sha256(np.round(x, 2).tobytes()).hexdigest()[:6]
    lines = [f"{year}{'N' if named else 'U'} same-on-both:" + " ".join(f"{k}={dig(v)}" for k, v in dict(sh=shared, hb=hb, pc=pc, cf=cf, prem0=prem0, ctr0=ctr0).items()) + f" n={len(new)} pens={int(pens.sum())}"]
    if have:
        w = RATE[year] * 52
        q = lambda x: round(float(x) / w, 2)
        c, ex, seen = Counter(), {}, {}
        for j, (n, copy, u) in enumerate(keys):
            seen[(n, copy, tuple(sorted(u)))] = (q(shared[j]), q(new[j]))
            a, b = q(shared[j]), q(new[j])
            h = homes[n]
            F = law_rates(h, u, year, named) if pens[j] else None
            F2 = law_rates(h, u, year, named, uc_all=True) if pens[j] else None
            exp = {a} if F is None else F
            t = "ok" if b in exp else "BAD"
            if t == "BAD" and b in ({a} if F2 is None else F2): t = "BADuc"
            if a != b or t != "ok":
                k = f"{t}{a:g}>{b:g}" + ("" if F is None or t != "ok" or b == max(F) else "^")
                c[k] += 1
                if t != "ok" and k not in ex: ex[k] = show(h, u) + f"F{F}"
        d1 = d2 = m1 = m2 = 0; e1 = e2 = ""
        for (n, copy, u), v in seen.items():
            if copy == 0:
                v1, v2 = seen[(n, 1, u)], seen[(n, 2, u)]
                m1 += v[0] != v1[0]; m2 += v[0] != v2[0]
                if v[1] != v1[1] and v[0] == v1[0]: d1 += 1; e1 = e1 or show(homes[n], list(u)) + f"{v}{v1}"
                if v[1] != v2[1] and v[0] == v2[0]: d2 += 1; e2 = e2 or show(homes[n], list(u)) + f"{v}{v2}"
        lost = int((ctr < ctr0 - .01).sum()); won = int((ctr > ctr0 + .01).sum())
        lines += [f"  moves(3 copies) {dict(sorted(c.items()))} CTR lose={lost} gain={won} order:new-only={d1} main={m1} rename:new-only={d2} main={m2}"]
        for k, v in list(ex.items())[:2]: lines.append(f"  {k} {v}")
        if e1: lines.append("  ORDER " + e1)
        if e2: lines.append("  RENAME " + e2)
    pytest.fail("\n".join(lines), pytrace=False)
