"""Throwaway: the law worked out home by home, over every way the carers at home can be placed."""
import itertools
import random
import numpy as np
from policyengine_uk import CountryTaxBenefitSystem, Simulation

VARS = CountryTaxBenefitSystem().variables
PREM = "council_tax_reduction_pensioner_severe_disability_premium"
OLD = "pension_age_severe_disability_premium"
CS = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
AS = "would_receive_aa_or_dla_care_but_for_hospital_stay"
PS = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CF = "is_cared_for_by_carer_benefit_recipient"
ST = "carer_benefit_for_caring_for_this_person"
WH = "disability_benefit_stopped_by_hospital_stay"
SAME = "partners_care_for_same_severely_disabled_person"
STATED = {"CARERS_ALLOWANCE": "CA", "UNIVERSAL_CREDIT_CARER_ELEMENT": "UC", "CARER_SUPPORT_PAYMENT": "CSP"}
STOP = {"PERSONAL_INDEPENDENCE_PAYMENT": "PIP", "ADULT_DISABILITY_PAYMENT": "ADP",
        "PENSION_AGE_DISABILITY_PAYMENT": "PADP", "SCOTTISH_ADULT_DISABILITY_LIVING_ALLOWANCE": "SADLA"}


def law_lists(nation, year):
    pay, care = {"AA", "DLA", "PIP"}, {"CA"}
    if nation == "SCOTLAND":
        pay |= {"ADP", "PADP", "SADLA"}
        care |= {"CSP"}
        if year >= 2016:
            care |= {"UC"}
    elif nation == "ENGLAND":
        pay |= {b for b, y in (("ADP", 2023), ("PADP", 2025), ("SADLA", 2026)) if year >= y}
        care |= {b for b, y in (("UC", 2016), ("CSP", 2025)) if year >= y}
    elif year >= 2017:
        care |= {"UC"}
    return pay, care


def draw(rng, year, named, nation=""):
    def person(couple, age):
        modern = year >= 2022
        p = {"age": age, "blind": rng.random() < 0.15}
        p["pay"] = rng.choices(["AA", "DLA", "PIP", "ADP", "CDP", None], [5, 1, 2, 1.5 * modern, 0.5 * (modern and year >= 2022), 2])[0]
        if nation == "SCOTLAND" and year >= 2024 and p["pay"] == "PIP":
            p["pay"] = "ADP"
        p["care"] = set(rng.choices(["", "CA", "UC", "CSP", "CSP UC", "CA UC"], [6, 3, 3, 2 * modern, 0.5 * modern, 0.5])[0].split())
        p["cs"] = rng.random() < (0.4 if couple else 0.1)
        p["as"] = rng.random() < (0.25 if couple else 0.05)
        p["ps"] = rng.random() < (0.25 if couple else 0.05)
        p["wh"] = rng.choice([None, None, "PERSONAL_INDEPENDENCE_PAYMENT"] + list(STOP)[1:] * modern)
        p["st"] = rng.choice([None] * 6 + ["CARERS_ALLOWANCE", "UNIVERSAL_CREDIT_CARER_ELEMENT"] + ["CARER_SUPPORT_PAYMENT"] * modern)
        p["cf"] = rng.random() < 0.5 if named else None
        return p
    units = [[person(True, rng.randint(67, 85)) for _ in "ab"]]
    for n in rng.choice([[], [], [1], [1], [1, 1], [2], [2]]):
        ages = [rng.choice([30, 45, 60, 88]) for _ in range(n)]
        units.append([person(False, ages[0] + 3 * i) for i in range(n)])
    order = list(range(len(units)))
    rng.shuffle(order)
    return [units[i] for i in order]


def simulate(nation, year, homes, reform=None, extra=None):
    people, bus, hhs = {}, {}, {}
    for h, home in enumerate(homes):
        members = []
        for u, unit in enumerate(home):
            ids = [f"p{h}_{u}_{i}" for i in range(len(unit))]
            members += ids
            for i, p in zip(ids, unit):
                f = {"age": p["age"], "is_blind": p["blind"], "state_pension": 14000 if p["age"] >= 67 else 0,
                     "aa_category": "HIGHER" if p["pay"] == "AA" else "NONE",
                     "dla_sc_category": "HIGHER" if p["pay"] == "DLA" else "NONE",
                     "pip_dl_category": "STANDARD" if p["pay"] == "PIP" else "NONE",
                     "adp_daily_living": 4000 if p["pay"] == "ADP" else 0,
                     "has_middle_or_higher_cdp_care_award": p["pay"] == "CDP",
                     "receives_carers_allowance": "CA" in p["care"], "receives_carer_support_payment": "CSP" in p["care"],
                     "has_uc_award_with_carer_element": "UC" in p["care"], CS: p["cs"], AS: p["as"], PS: p["ps"],
                     WH: p["wh"] or "NOT_STATED", ST: p["st"] or "NOT_STATED"}
                if p["cf"] is not None:
                    f[CF] = p["cf"]
                people[i] = {k: {year: v} for k, v in f.items() if k in VARS}
            bus[f"b{h}_{u}"] = {"members": ids, "would_claim_uc": {year: False}}
        hhs[f"h{h}"] = {"members": members, "country": {year: nation},
                        "region": {year: "SOUTH_EAST" if nation == "ENGLAND" else nation},
                        "tenure_type": {year: "OWNED_OUTRIGHT"}, "council_tax": {year: 2000}, "savings": {year: 0}}
    kw = {"reform": reform} if reform else {}
    return Simulation(situation={"people": people, "benunits": bus, "households": hhs}, **kw)


def placements(home, same, stated_binds=True, patients_excluded=True, own_family_first=False):
    """Every way of giving each carer at home one other person who gets a disability benefit, or nobody."""
    everyone = [(u, i) for u, unit in enumerate(home) for i in range(len(unit))]
    get = lambda x: home[x[0]][x[1]]
    carers = []
    for x in everyone:
        p = get(x)
        kinds = set(p["care"])
        others = [q for j, q in enumerate(home[x[0]]) if j != x[1]]
        if kinds == {"UC"} and same[x[0]] and any(q["care"] & {"CA", "CSP"} for q in others):
            continue  # one entitlement between the two of them
        if kinds:
            carers.append((x, kinds))
    options = []
    for x, kinds in carers:
        o = [None]
        for t in everyone:
            q = get(t)
            if t == x or q["pay"] is None or (patients_excluded and q["cs"]):
                continue
            if stated_binds and q["st"] and not q["cs"] and STATED[q["st"]] not in kinds:
                continue
            o.append(t)
        options.append(o)
    for pick in itertools.product(*options):
        used = [t for t in pick if t]
        if len(set(used)) == len(used):
            yield {t: kinds for t, (x, kinds) in zip(pick, carers) if t}


def rates(nation, year, home, u, has):
    """Rates under the scheme, where has[i] says that a listed carer is paid for i."""
    pay, care = law_lists(nation, year)
    unit = home[u]
    for v, other in enumerate(home):
        if v != u and any(not (p["blind"] or p["pay"] in pay) for p in other):
            return 0
    real = [p["pay"] in pay for p in unit]
    deemed = [r or p["as"] or (p["ps"] and (p["wh"] is None or STOP[p["wh"]] in pay)) for r, p in zip(real, unit)]
    child = [nation == "SCOTLAND" and p["pay"] == "CDP" for p in unit]
    def both(x):
        return all(a or c for a, c in zip(x, child)) and any(x)
    stopped = [p["cs"] and (p["st"] is None or STATED[p["st"]] in care) for p in unit]
    if both(deemed):
        counted = [a or b for a, b in zip(stopped, has)]
        if all(counted):
            return 0
        return 1 if any(counted) or not both(real) else 2
    for i in (0, 1):
        if real[i] and not real[1 - i] and unit[1 - i]["blind"]:
            return 0 if has[i] else 1
    return 0


def lawful(nation, year, home, u, same, named):
    """(answers that some state of the facts allows, answers where as many carers as can care for someone at home do)"""
    _, care = law_lists(nation, year)
    unit = home[u]
    if named:
        wide, tight = [], []
        for i, p in enumerate(unit):
            if not p["cf"]:
                wide.append({False}); tight.append({False}); continue
            if p["st"]:
                a = {STATED[p["st"]] in care}
                wide.append(a); tight.append(a); continue
            wide.append({True, False})
            near = {bool(q["care"] & care) for v, x in enumerate(home) for j, q in enumerate(x) if q["care"] and (v, j) != (u, i)}
            tight.append(near or {True})
        f = lambda s: {rates(nation, year, home, u, c) for c in itertools.product(*s)}
        return f(wide), f(tight)
    f = lambda way: rates(nation, year, home, u, [bool(way.get((u, i), set()) & care) for i in (0, 1)])
    wide = {f(w) for w in placements(home, same)} | {f(w) for w in placements(home, same, patients_excluded=False)}
    ways = list(placements(home, same))
    most = max(map(len, ways))
    return wide, {f(w) for w in ways if len(w) == most}
