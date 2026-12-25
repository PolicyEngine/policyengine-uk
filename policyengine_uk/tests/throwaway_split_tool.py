"""Throwaway: drawn homes of two to four adults, this change against main's premium."""
import hashlib, random
from collections import Counter

import numpy as np

from policyengine_uk import Simulation
from policyengine_uk import CountryTaxBenefitSystem

system = CountryTaxBenefitSystem()

PREMIUM = "council_tax_reduction_pensioner_severe_disability_premium"
OLD = "pension_age_severe_disability_premium"
CS = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
AS = "would_receive_aa_or_dla_care_but_for_hospital_stay"
PS = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CF = "is_cared_for_by_carer_benefit_recipient"
ST = "carer_benefit_for_caring_for_this_person"
WHICH = "disability_benefit_stopped_by_hospital_stay"
SAME = "partners_care_for_same_severely_disabled_person"
KINDS = ["NOT_STATED", "PERSONAL_INDEPENDENCE_PAYMENT", "ADULT_DISABILITY_PAYMENT",
         "PENSION_AGE_DISABILITY_PAYMENT", "SCOTTISH_ADULT_DISABILITY_LIVING_ALLOWANCE"]
YEARS = [2015, 2016, 2017, 2022, 2023, 2024, 2025, 2026]
CASES = [(n, y) for n in ("ENGLAND", "SCOTLAND", "WALES") for y in YEARS]


def draw_person(rng, couple, named, hospital):
    f = {"age": rng.randint(66, 85) if couple else rng.choice([19, 40, 45, 60, 70, 82])}
    f["_pay"] = rng.choices(["AA", None, "ADP", "CDP"], [6, 3, 1, 1])[0]
    f["is_blind"] = rng.random() < 0.2
    c = rng.choices(["", "CA", "CSP", "UC", "CSP UC"], [5, 3, 3, 3, 1])[0].split()
    f["_c"] = c
    if named:
        f[CF] = rng.random() < 0.55
    f[ST] = rng.choice(["NOT_STATED"] * 5 + ["CARERS_ALLOWANCE", "UNIVERSAL_CREDIT_CARER_ELEMENT", "CARER_SUPPORT_PAYMENT"])
    w = 0.4 if couple else 0.1
    f[CS] = hospital and rng.random() < w
    f[AS] = hospital and rng.random() < w * 0.7
    f[PS] = hospital and rng.random() < w * 0.7
    f[WHICH] = rng.choice(KINDS[:1] * 3 + KINDS)
    return f


def draw_home(rng, named, hospital):
    units = [[draw_person(rng, True, named, hospital) for _ in "ab"]]
    kind = rng.choice(["none", "one", "two", "two", "couple", "couple"])
    old = rng.random() < 0.15
    more = {"none": [], "one": [1], "two": [1, 1], "couple": [2]}[kind]
    for n in more:
        units.append([draw_person(rng, old and n == 2, named, hospital) for _ in range(n)])
        if n == 2 and not old:
            for f in units[-1]:
                f["age"] = rng.choice([45, 50, 55, 60])
    rng.shuffle(units)
    return units, [rng.choice([None, None, True, False]) for _ in units]


def simulate(nation, year, homes, **extra):
    people, benunits, households, flat = {}, {}, {}, []
    for h, (units, same) in enumerate(homes):
        members = []
        for u, unit in enumerate(units):
            ids = [f"p{h}_{u}_{i}" for i in range(len(unit))]
            members += ids
            for i, f in zip(ids, unit):
                facts = {k: v for k, v in f.items() if k[0] != "_"}
                facts["state_pension"] = 14000 if f["age"] >= 66 else 0
                facts["aa_category"] = "HIGHER" if f["_pay"] == "AA" else "NONE"
                facts["adp_daily_living"] = 4000 if f["_pay"] == "ADP" else 0
                facts["has_middle_or_higher_cdp_care_award"] = f["_pay"] == "CDP"
                facts["receives_carers_allowance"] = "CA" in f["_c"]
                facts["receives_carer_support_payment"] = "CSP" in f["_c"]
                facts["has_uc_award_with_carer_element"] = "UC" in f["_c"]
                people[i] = {k: {year: v} for k, v in facts.items() if k in system.variables}
            benunits[f"b{h}_{u}"] = {"members": ids, "would_claim_uc": {year: False}}
            if same[u] is not None:
                benunits[f"b{h}_{u}"][SAME] = {year: same[u]}
            flat.append((h, u))
        households[f"h{h}"] = {"members": members, "country": {year: nation},
            "region": {year: "SOUTH_EAST" if nation == "ENGLAND" else nation},
            "tenure_type": {year: "OWNED_OUTRIGHT"}, "council_tax": {year: 2000}, "savings": {year: 0}}
    # an input is given for everyone or for nobody
    sim = Simulation(situation={"people": people, "benunits": benunits, "households": households})
    for k, v in extra.items():
        sim.set_input(k, year, v)
    return sim, flat


def lists(nation, year):
    s, e = nation == "SCOTLAND", nation == "ENGLAND"
    pay = {"AA"} | ({"ADP"} if s or (e and year >= 2023) else set())
    stop = {KINDS[0], KINDS[1]}
    stop |= {KINDS[2]} if s or (e and year >= 2023) else set()
    stop |= {KINDS[3]} if s or (e and year >= 2025) else set()
    stop |= {KINDS[4]} if s or (e and year >= 2026) else set()
    care = {"CA"} | ({"CSP"} if s or (e and year >= 2025) else set())
    care |= {"UC"} if year >= (2017 if nation == "WALES" else 2016) else set()
    return pay, stop, care


NAME = {"CARERS_ALLOWANCE": "CA", "UNIVERSAL_CREDIT_CARER_ELEMENT": "UC", "CARER_SUPPORT_PAYMENT": "CSP"}


def expect(nation, year, units, u, info, named):
    """(rates or None for main's, reasons), worked out one home at a time from the law.
    info(u, i) gives main's answers: cared for, shared receipt, can apply, partners' rule."""
    pay, stop, care = lists(nation, year)
    unit = units[u]
    k = len(unit)
    paid = [info(u, i)["shared"] and unit[i]["_pay"] in pay for i in range(k)]
    child = [nation == "SCOTLAND" and info(u, i)["shared"] and unit[i]["_pay"] == "CDP" for i in range(k)]
    deemed = [paid[i] or unit[i][AS] or (unit[i][PS] and unit[i][WHICH] in stop) for i in range(k)]
    apply = [info(u, i)["apply"] for i in range(k)]

    def ok(has):
        return all(has) or (all(h or c for h, c in zip(has, child)) and any(h and a for h, a in zip(has, apply)))

    stopped = [f[CS] and (f[ST] == "NOT_STATED" or NAME[f[ST]] in care) for f in unit]
    if not ok(deemed) or (ok(paid) and not any(stopped)):
        return None, None
    everyone = [(v, j) for v in range(len(units)) for j in range(len(units[v]))]

    def main_carer(v, j):
        f = units[v][j]
        if set(f["_c"]) & {"CA", "CSP"}:
            return True
        partner = any(set(x["_c"]) & {"CA", "CSP"} for x in units[v])
        return "UC" in f["_c"] and not (partner and info(v, j)["same"])

    has = []
    for i, f in enumerate(unit):
        yes = stopped[i]
        if info(u, i)["cared"] and not yes:
            if True:
                others = [x for x in everyone if x != (u, i)]
                if named:
                    others = [x for x in others if units[x[0]][x[1]]["_c"]]
                else:
                    others = [x for x in others if main_carer(*x)]
                    family = [x for x in others if x[0] == u]
                    others = family or others
                good = [bool(set(units[v][j]["_c"]) & care) for v, j in others]
                if f[ST] == "NOT_STATED":
                    yes = all(good)
                else:
                    yes = NAME[f[ST]] in care and (named or any(good))
        has.append(bool(yes))
    bar = [x for v, x in enumerate(units) if v != u for x in x]
    bar = [(v, j) for v, j in everyone if v != u and not units[v][j]["is_blind"]
           and not (info(v, j)["shared"] and units[v][j]["_pay"] in pay)]
    why = []
    if bar:
        why.append("resident 6(6)(a), 6(2)(b)(iii)")
    if all(has):
        why.append("both have a carer 6(2)(b), 6(7)(d)")
    if why:
        return 0, why
    return 1, ["one rate: stopped carer 6(7)(d), Part 4" if any(stopped) else "one rate: only by 6(7), Part 4"]


def answers(sim, year, flat, homes):
    person = {}
    n = 0
    v = {k: np.asarray(sim.calculate(k, year)) for k in (CF, "receives_severe_disability_premium_qualifying_benefit",
        "council_tax_reduction_liable_person", "has_attained_state_pension_credit_qualifying_age",
        "is_council_tax_reduction_applicant", "is_claimant_or_partner")}
    same = np.asarray(sim.calculate(SAME, year))
    for b, (h, u) in enumerate(flat):
        for i in range(len(homes[h][0][u])):
            a = {k: x[n] for k, x in v.items()}
            person[h, u, i] = dict(cared=a[CF], shared=a["receives_severe_disability_premium_qualifying_benefit"],
                liable=a["council_tax_reduction_liable_person"] and a["has_attained_state_pension_credit_qualifying_age"],
                named=a["is_council_tax_reduction_applicant"], same=same[b], cp=a["is_claimant_or_partner"])
            n += 1
        ids = [person[h, u, i] for i in range(len(homes[h][0][u]))]
        chosen = [x["liable"] and x["named"] for x in ids]
        for x, c in zip(ids, chosen):
            x["apply"] = c if sum(chosen) == 1 else x["liable"]
            assert x["cp"], ([[(f["age"]) for f in q] for q in homes[h][0]], h, u, [z["cp"] for z in ids], [z["named"] for z in ids], len(v[CF]), n)
    return person


