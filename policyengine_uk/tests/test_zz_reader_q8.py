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

@pytest.mark.parametrize("seed", range(8))
def test_more(seed):
    year, named = [(2026, True), (2026, False), (2025, True), (2024, False), (2024, True), (2017, False), (2017, True), (2026, True)][seed]
    r = random.Random(9000 + seed)
    homes = [draw(r, year, named) for _ in range(330)]
    s, keys = build(homes, year, named, True)
    sim = Simulation(situation=s)
    w = RATE[year] * 52
    a_, b_, pens = (np.asarray(sim.calculate(v, year), dtype=float) for v in (SH, P, "council_tax_reduction_pensioner"))
    c, ex = Counter(), {}
    seen = {}
    for j, (n, copy, u) in enumerate(keys):
        a, b, h = round(a_[j] / w, 2), round(b_[j] / w, 2), homes[n]
        seen[(n, copy, tuple(sorted(u)))] = (a, b)
        if not pens[j]: continue
        F = law_rates(h, u, year, named); G = law_rates(h, u, year, named, anytype=True)
        ok = b in ({a} if F is None else F); ok2 = b in ({a} if G is None else G)
        if a > b or not ok:
            k = f"{'' if ok else ('TYPE ' if ok2 else 'BAD ')}{a:g}>{b:g} {reason(h, u, year, named) if a > b else ''}"
            c[k] += 1
            if not ok and not ok2 and len(ex) < 3: ex[show(h, u)] = f"{a}>{b} F{F}"
    o = sum(seen[(n, 0, u)] != seen[(n, 1, u)] for (n, cp, u) in seen if cp == 0)
    m = sum(seen[(n, 0, u)] != seen[(n, 2, u)] for (n, cp, u) in seen if cp == 0)
    e = next((show(homes[n], list(u)) + str((seen[(n, 0, u)], seen[(n, 2, u)])) for (n, cp, u) in seen if cp == 0 and seen[(n, 0, u)] != seen[(n, 2, u)]), "")
    pytest.fail(f"{year}{'N' if named else 'U'} homes=330x3 order-diff={o} rename-diff={m} {dict(sorted(c.items()))}\n  EX {ex}\n  RN {e}", pytrace=False)

def one(year, nation, couple, others, extra=None):
    """The couple's figures for one home typed out in full."""
    names = [f"p{i}" for i in range(2 + len(others))]
    ppl = {}
    for i, f in enumerate([*couple, *others]):
        ppl[names[i]] = {k: {year: v} for k, v in {"age": 80 - 2 * i if i < 2 else 40, "state_pension": 14000 if i < 2 else 0, "receives_carers_allowance": False, "receives_carer_support_payment": False, "has_uc_award_with_carer_element": False, **f}.items()}
    s = dict(people=ppl, benunits={"c": dict(members=names[:2]), **{x + "u": dict(members=[x], would_claim_uc={year: False}) for x in names[2:]}},
             households={"h": dict(members=names, country={year: nation}, region={year: "SOUTH_EAST" if nation == "ENGLAND" else nation}, tenure_type={year: "OWNED_OUTRIGHT"}, council_tax={year: 2000}, savings={year: 0})})
    out = []
    for old in (True, False):
        sim = Simulation(situation=s, **(extra or {}))
        if old: sim.set_input(P, year, sim.calculate(SH, year))
        sim2 = sim
        out += [round(float(sim2.calculate(P, year)[0]), 2), round(float(sim2.calculate("council_tax_reduction", year)[0]), 2)]
    return out

def test_typed():
    AAH, L = {"aa_category": "HIGHER"}, []
    for nat in ("ENGLAND", "SCOTLAND", "WALES"):
        for y in (2015, 2016, 2017):
            L.append(f"UC stopped {nat[0]}{y} " + str(one(y, nat, [{**AAH, CS: True, CB: "UNIVERSAL_CREDIT_CARER_ELEMENT"}, AAH], [])) + " +paid UC resident " + str(one(y, nat, [{**AAH, CS: True, CB: "CARERS_ALLOWANCE"}, AAH], [{"pip_dl_category": "STANDARD", "has_uc_award_with_carer_element": True}])))
    L.append("E2026 A stopped, A paid CA for B, B stated CSP / unstated " + str([one(2026, "ENGLAND", [{**AAH, CS: True, "receives_carers_allowance": True}, {**AAH, CB: x}], []) for x in ("CARER_SUPPORT_PAYMENT", "NOT_STATED")]))
    # name dependence: Welsh couple, B named, a resident named too, one CA carer and one CSP carer
    for who in (("a", "b"), ("b", "a")):
        y = 2026; w = {"receives_carers_allowance": False, "receives_carer_support_payment": False, "has_uc_award_with_carer_element": False, CF: False}
        ppl = {"x": {**w, **AAH, "age": 80, CS: True, "state_pension": 14000}, who[0]: {**w, **AAH, "age": 78, CF: True, "state_pension": 14000},
               who[1]: {**w, "age": 40, "pip_dl_category": "STANDARD", CF: True}, "s": {**w, "age": 41, "pip_dl_category": "STANDARD", "receives_carers_allowance": True}, "t": {**w, "age": 42, "pip_dl_category": "STANDARD", "receives_carer_support_payment": True}}
        s = dict(people={k: {a: {y: b} for a, b in v.items()} for k, v in ppl.items()}, benunits={"c": dict(members=["x", who[0]]), **{k + "u": dict(members=[k], would_claim_uc={y: False}) for k in (who[1], "s", "t")}},
                 households={"h": dict(members=list(ppl), country={y: "WALES"}, region={y: "WALES"}, tenure_type={y: "OWNED_OUTRIGHT"}, council_tax={y: 2000}, savings={y: 0})})
        sim = Simulation(situation=s)
        L.append(f"NAME partner={who[0]} resident={who[1]} main-premium={sim.calculate(SH, y)[0]:.2f} new={sim.calculate(P, y)[0]:.2f} ctr={sim.calculate('council_tax_reduction', y)[0]:.2f}")
    # edges
    for nm, a, b, kw in [("zero SP", {"state_pension": 0}, {"state_pension": 0}, {}), ("negative self-emp", {"self_employment_income": -5000}, {}, {}), ("reform 100", {}, {}, {"reform": {"gov.dwp.disability_premia.severe_single": {"2026-01-01.2030-12-31": 100}}})]:
        L.append(nm + " " + str(one(2026, "ENGLAND", [{**AAH, **a}, {AA: True, **b}], [], kw)))
    pytest.fail("\n".join(L), pytrace=False)

def test_search():
    from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._hospital_stay import _match_carers
    r = random.Random(5); n = bad = lessl = names = 0; e = ""
    def all_(ts, paid, wanted):
        if not ts: yield {}; return
        t, *rest = ts
        yield from all_(rest, paid, wanted)
        for c, b in paid.items():
            if c != t and wanted[t] in (None, b):
                for m in all_(rest, {k: v for k, v in paid.items() if k != c}, wanted): yield {**m, t: c}
    for _ in range(4000):
        k = r.randint(2, 5)
        wanted = {i: r.choice([None, None, 0, 1, 2]) for i in range(k) if r.random() < .6}
        paid = {i: r.randint(0, 2) for i in range(k) if r.random() < .7}
        listed = [paid.get(i, 0) != 2 for i in range(k)]
        sc = lambda m: (sum(wanted[t] is not None for t in m), len(m), sum(wanted[t] is None and listed[c] for t, c in m.items()))
        got = _match_carers(wanted, paid, listed, list(range(k))); best = max(map(sc, all_(list(wanted), paid, wanted)))
        n += 1; bad += sc(got)[:2] != best[:2]
        if sc(got)[:2] == best[:2] and sc(got)[2] < best[2]:
            lessl += 1; e = e or f"wanted{wanted} paid{paid} got{got} best{best}"
        alt = _match_carers(wanted, paid, listed, [9 - i for i in range(k)])
        f = lambda m: {t: listed[c] for t, c in m.items() if wanted[t] is None}
        names += f(got) != f(alt)
    pytest.fail(f"SEARCH n={n} fewer-matches={bad} fewer-listed-than-best={lessl} answer-turns-on-names={names} {e}", pytrace=False)
