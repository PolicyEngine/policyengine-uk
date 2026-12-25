"""Drawn made-up homes against a rule worked by hand from SI 2002/1792 Schedule II."""

import hashlib
import random
from fractions import Fraction as Fr
import numpy as np
import pytest
from policyengine_uk import Simulation

W = 52
BANDS={2015: [(0, 14.55), (129.0, 33.4), (189.0, 45.85), (246.0, 75.05), (328.0, 85.45), (408.0, 93.8)], 2016: [(0, 14.65), (133.0, 33.65), (195.0, 46.2), (253.0, 75.6), (338.0, 86.1), (420.0, 94.5)], 2017: [(0, 14.8), (136.0, 34.0), (200.0, 46.65), (259.0, 76.35), (346.0, 86.95), (430.0, 95.45)], 2018: [(0, 15.25), (139.0, 35.0), (204.0, 48.05), (265.0, 78.65), (354.0, 89.55), (439.0, 98.3)], 2019: [(0, 15.6), (143.0, 35.85), (209.0, 49.2), (272.0, 80.55), (363.0, 91.7), (451.0, 100.65)], 2020: [(0, 15.85), (149.0, 36.45), (217.0, 50.05), (283.0, 81.9), (377.0, 93.25), (469.0, 102.35)], 2021: [(0, 15.95), (149.0, 36.65), (217.0, 50.3), (283.0, 82.3), (377.0, 93.7), (469.0, 102.85)], 2022: [(0, 16.45), (154.0, 37.8), (224.0, 51.85), (292.0, 84.85), (389.0, 96.6), (484.0, 106.05)], 2023: [(0, 18.1), (162.0, 41.6), (236.0, 57.1), (308.0, 93.4), (410.0, 106.35), (511.0, 116.75)], 2024: [(0, 19.3), (176.0, 44.4), (256.0, 60.95), (334.0, 99.65), (445.0, 113.5), (554.0, 124.55)], 2025: [(0, 19.65), (183.0, 45.15), (266.0, 62.0), (348.0, 101.35), (463.0, 115.45), (577.0, 126.65)], 2026: [(0, 20.4), (192.0, 46.85), (279.0, 64.35), (365.0, 105.2), (485.0, 119.85), (605.0, 131.45)]}
X = "pension_credit_non_dependant_exception"
COST = "pension_credit_eligible_housing_costs"
NATIONS = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
NOCLAIM = {k: False for k in ("claims_all_entitled_benefits", "would_claim_uc", "would_claim_pc", "would_claim_IS", "would_claim_WTC", "would_claim_CTC", "would_claim_child_benefit", "would_claim_housing_benefit")}
EXEMPTING = ("is_blind", "attendance_allowance", "dla_sc", "pip_dl", "adp_daily_living", "armed_forces_independence_payment")


def pence(r, lo, hi):
    return r.randint(int(lo * 100), int(hi * 100))


def wage(r, year, p, q=None):
    """Weekly pence in one or more amounts, often on a limit or a penny under it."""
    if year <= 2026 and r.random() < 0.5:
        total = int(r.choice(BANDS[year][1:])[0] * 100) - r.choice([0, 0, 1])
    else:
        total = pence(r, 20, 750)
        if year > 2026:
            total = total // 100 * 100 + 37
    parts = [total]
    names = ["employment_income"]
    if r.random() < 0.4 and total > 3000:
        a = pence(r, 1, 25)
        parts = [total - a, a]
        names.append(r.choice(["savings_interest_income", "private_pension_income", "carers_allowance", "dividend_income"]))
    p["_income"] = 0
    if q is not None and r.random() < 0.6 and parts[0] > 4000:
        a = pence(r, 5, parts[0] / 100 - 10)
        parts[0] -= a
        q["employment_income"] = a * W / 100
        q["_income"] = a
        q["weekly_hours"] = r.choice([4, 10, 15, 16, 20])
    for n, v in zip(names, parts):
        p[n] = v * W / 100
        p["_income"] += v
    p["weekly_hours"] = r.choice([8, 15, 15.5, 16, 17, 30, 37, 45])


def report(p, name, weekly):
    p[name] = weekly * W
    p["_income"] = p.get("_income", 0) + weekly * 100


def grown(r, year, own):
    age = r.choice([16, 17, 18, 18, 19, 19, 20, 22, 24, 25, 26, 28])
    p = {"age": age, "_income": 0}
    kind = r.choice(["work", "work", "idle", "student", "pupil", "jsa", "is", "uc", "esa", "ftonly", "none"])
    if kind != "none":
        p["current_education"] = "NOT_IN_EDUCATION"
    if kind == "work":
        wage(r, year, p)
    elif kind == "student":
        p.update(r.choice([{"in_HE": True}, {"current_education": "TERTIARY"}]))
        if r.random() < 0.5:
            wage(r, year, p)
    elif kind == "pupil":
        if age > 18:
            p["age"] = 18
        p.update(current_education="UPPER_SECONDARY", is_in_full_time_education=True)
    elif kind == "ftonly" and age >= 20:
        p["is_in_full_time_education"] = True
    elif kind in ("jsa", "is", "uc", "esa") and age >= 18:
        name = {"jsa": "jsa_income_reported", "is": "income_support_reported", "uc": "universal_credit_reported", "esa": "esa_income_reported"}[kind]
        if kind in ("uc", "esa") and r.random() < 0.5:
            wage(r, year, p)
        report(p, name, r.choice([10, 40, 70]))
    return p


def maybe(r, p, q, year):
    """Things that touch any adult who isn't a claimant."""
    if r.random() < 0.07:
        p[X] = r.choice(["ADDITIONAL_SPOUSE", "CHARITY_CARER", "LODGER_HOUSEHOLD", "CO_OWNER", "HOME_ELSEWHERE", "YOUTH_TRAINING_ALLOWANCE"])
    if r.random() < 0.06 and "weekly_hours" in p:
        n = r.choice(["statutory_sick_pay", "statutory_maternity_pay", "maternity_allowance", "statutory_paternity_pay"])
        report(p, n, r.choice([50, 100]))
        p["_leave"] = True
    if r.random() < 0.08:
        p[r.choice(["pip_dl", "dla_m", "attendance_allowance", "is_blind"])] = True if False else 60 * W
        if "is_blind" in p:
            p["is_blind"] = True


def draw(r, year):
    units = []
    for i in range(r.choice([1, 1, 1, 2, 2, 3])):
        two = r.random() < 0.35
        people = [{"age": r.randint(70, 86), "state_pension": r.choice([90, 130, 170, 260]) * W} for _ in range(1 + two)]
        if r.random() < 0.12:
            n = r.choice(EXEMPTING)
            r.choice(people)[n] = True if n == "is_blind" else 70 * W
        kids = [grown(r, year, True) for _ in range(r.choice([0, 0, 1, 1, 2]))]
        for k in kids:
            maybe(r, k, None, year)
        unit = {**{k: True for k in NOCLAIM}, COST: r.choice([5, 20, 33.33, 60, 95.5, 150, 210]) * W}
        units.append({"people": people + kids, "couple": 1 + two, "unit": unit, "costs": True})
    for i in range(r.choice([0, 1, 1, 2, 2, 3])):
        kind = r.choice(["adult", "adult", "couple", "couple", "parent", "old", "lodger", "relative", "tenant", "bill", "young", "young"])
        q = None
        unit = dict(NOCLAIM)
        p = {"age": r.randint(50, 58), "_income": 0}
        people = [p]
        two = kind == "couple" or (kind in ("lodger", "relative", "tenant", "old") and r.random() < 0.4)
        if kind == "old":
            p["age"] = r.randint(70, 80)
            v = r.choice([90, 300])
            p["state_pension"] = v * W
            p["_income"] = v * 100
            if r.random() < 0.4:
                report(p, "pension_credit_reported", 30)
            elif r.random() < 0.3:
                p["in_HE"] = True
        if kind == "young":
            p["age"] = r.randint(18, 27)
            p["current_education"] = "NOT_IN_EDUCATION"
            n = r.choice(["income_support_reported", "jsa_income_reported", "esa_income_reported", "universal_credit_reported", None])
            if n in ("esa_income_reported", "universal_credit_reported") and r.random() < 0.4:
                wage(r, year, p)
            if n:
                report(p, n, 55)
            else:
                wage(r, year, p)
        if two:
            q = {"age": p["age"] - r.randint(0, 4), "_income": 0}
            people.append(q)
        if kind not in ("old", "young") and r.random() < 0.7:
            wage(r, year, p, q)
        if kind in ("parent", "lodger", "relative", "tenant") and r.random() < 0.7:
            people.append(grown(r, year, False))
            if people[-1].get("is_in_full_time_education") and people[-1]["age"] < 20:
                for x in people[: 1 + two]:
                    for n in list(x):
                        if n not in ("age",):
                            del x[n]
                    x["_income"] = 0
        for x in people:
            maybe(r, x, None, year)
        if kind in ("lodger", "relative"):
            p[r.choice(["rent_paid_as_lodger", "rent_paid_as_boarder"])] = 70 * W
            p["personal_rent"] = 70 * W
            if r.random() < 0.25:
                p["householder_rent_agreement_type"] = r.choice(["NON_COMMERCIAL", "COMMERCIAL"])
        if kind == "relative" or (kind == "lodger" and r.random() < 0.0):
            p["householder_relationship"] = r.choice(["CLOSE_RELATIVE", "PARENT"])
        if kind == "lodger" and len(people) > 1 + two and r.random() < 0.3:
            people[-1]["householder_relationship"] = "CLOSE_RELATIVE"
        if kind == "tenant":
            unit["liable_for_share_of_household_rent"] = True
        if kind == "bill":
            p["personal_rent"] = 80 * W
        if r.random() < 0.3:
            unit["non_dependant_normally_resides_with"] = r.choice(["HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"])
        units.append({"people": people, "couple": 1 + two, "unit": unit, "costs": False, "kind": kind})
    heads = [i for i, u in enumerate(units) if u["costs"] or u["kind"] in ("adult", "couple", "parent", "old", "relative", "tenant")]
    head = 0 if r.random() < 0.6 else r.choice(heads)
    units[head]["people"][0]["is_household_head"] = True
    home = {"country": r.choice(NATIONS), "tenure_type": "OWNED_OUTRIGHT"}
    hb = None
    costly = [u for u in units if u["costs"]]
    if head == 0 and len(costly) == 1 and not any(u.get("kind") in ("tenant", "bill", "lodger") for u in units) and r.random() < 0.3:
        home.update(tenure_type="RENT_FROM_HA", rent=160 * W)
        units[0]["people"][0]["personal_rent"] = 160 * W
        hb = r.choice(["reported", "calculated"])
        if hb == "reported":
            units[0]["people"][0]["housing_benefit_reported"] = 60 * W
        else:
            for x in units[0]["people"][: units[0]["couple"]]:
                x["state_pension"] = 90 * W
    order = list(range(len(units)))
    r.shuffle(order)
    return {"units": [units[i] for i in order], "head": order.index(head), "home": home, "hb": hb, "year": year}


def scale(year, weekly, bands):
    amount = bands[0][1]
    for limit, a in bands:
        if weekly >= Fr(str(limit)):
            amount = a
    return Fr(str(amount))


def personal(p, couple, year):
    """Paragraphs 2 and 14(7): (exempt, in remunerative work)."""
    age = p["age"]
    pupil = not couple and age == 18 and p.get("current_education") == "UPPER_SECONDARY"
    enrolled = p.get("in_HE") or p.get("is_in_full_time_education") or p.get("current_education", "NOT_IN_EDUCATION") != "NOT_IN_EDUCATION"
    student = enrolled and age < 66 and not pupil
    isjsa = p.get("income_support_reported", 0) > 0 or p.get("jsa_income_reported", 0) > 0
    esa = p.get("esa_income_reported", 0) > 0
    uc = p.get("universal_credit_reported", 0) > 0 and not p.get("employment_income", 0) and not p.get("_leave")
    exempt = age < 18 or student or p.get(X) in ("HOME_ELSEWHERE", "YOUTH_TRAINING_ALLOWANCE") or (age < 25 and (isjsa or esa or uc)) or p.get("pension_credit_reported", 0) > 0
    work = p.get("weekly_hours", 0) >= 16 and not isjsa and not p.get("_leave")
    hb_misses = (pupil and age >= 18) or (enrolled and age >= 66)
    return exempt, work, hb_misses


def hand(h, bands):
    units, head, year = h["units"], h["head"], h["year"]
    tenant = [i == head or u["unit"].get("liable_for_share_of_household_rent", False) for i, u in enumerate(units)]
    payers = [i for i, u in enumerate(units) if u["costs"]]
    due = {i: Fr(0) for i in payers}
    for g, G in enumerate(units):
        n = G["couple"]
        people = G["people"]
        close = lambda x: x.get("householder_relationship") in ("CLOSE_RELATIVE", "PARENT")
        couple_close = any(close(x) for x in people[:n])
        paid = any(x.get("rent_paid_as_lodger") or x.get("rent_paid_as_boarder") for x in people[:n]) and g != head
        lodgers = paid and not couple_close and people[0].get("householder_rent_agreement_type") != "NON_COMMERCIAL"
        groups = [(people[:n], True)] + [([x], False) for x in people[n:]]
        for members, is_couple in groups:
            if is_couple and G["costs"]:
                continue
            codes = {x.get(X) for x in members}
            rel = couple_close if is_couple else close(members[0])
            if codes & {"ADDITIONAL_SPOUSE", "CHARITY_CARER", "CO_OWNER"}:
                continue
            if (lodgers or "LODGER_HOUSEHOLD" in codes) and not rel:
                continue
            facts = [personal(x, is_couple, year) for x in members]
            income = Fr(sum(x["_income"] for x in members)) / 100
            best = Fr(0)
            for x, (exempt, work, misses) in zip(members, facts):
                if exempt or (h["hb"] == "reported") or (h["hb"] == "calculated" and not misses and not all(f[0] or f[2] for f in facts)):
                    continue
                best = max(best, scale(year, income, bands) if work else Fr(str(bands[0][1])))
            if h["hb"] == "calculated" and any(not f[2] and not f[0] for f in facts):
                best = Fr(0)
            hosts = []
            sharers = [i for i in payers if i != head]
            for f in payers:
                if f == g:
                    if members[0]["age"] >= 20:
                        hosts.append(f)
                    continue
                where = G["unit"].get("non_dependant_normally_resides_with")
                if where and not G["costs"] and sharers:
                    if (f == head) != (where == "HOUSEHOLD_HEAD_FAMILY"):
                        continue
                if G.get("kind") == "bill" and not tenant[g]:
                    continue
                if is_couple and tenant[g] and tenant[f]:
                    continue
                hosts.append(f)
            total = sum(Fr(str(round(units[f]["unit"][COST] * 100))) for f in hosts)
            for f in hosts:
                part = best
                if len(hosts) > 1:
                    part = best * Fr(str(round(units[f]["unit"][COST] * 100))) / total
                    part = Fr(int(part * 100 + Fr(1, 2)), 100)
                due[f] += part
    out = []
    for f in payers:
        U = units[f]
        cost = Fr(round(U["unit"][COST] * 100), 5200)
        up = Fr(-(-(cost * 100).numerator // (cost * 100).denominator), 100)
        free = any(x.get(n) for x in U["people"][: U["couple"]] for n in EXEMPTING)
        out.append(float(up if free else max(Fr(0), up - due[f])))
    return out


def build(homes, year, costs=True):
    people, benunits, households = {}, {}, {}
    for j, h in enumerate(homes):
        names = []
        for i, u in enumerate(h["units"]):
            mine = []
            for k, p in enumerate(u["people"]):
                n = f"p{j}_{i}_{k}"
                mine.append(n)
                people[n] = {a: {year: b} for a, b in p.items() if a[0] != "_" and (costs or a != X)}
            benunits[f"b{j}_{i}"] = {"members": mine, **{a: {year: b} for a, b in u["unit"].items() if costs or a != COST}}
            names += mine
        households[f"h{j}"] = {"members": names, **{a: {year: b} for a, b in h["home"].items()}}
    return Simulation(situation={"people": people, "benunits": benunits, "households": households})


def bands_for(sim, year):
    if year <= 2026:
        return BANDS[year]
    p = sim.tax_benefit_system.parameters(f"{year}-06-01").gov.dwp.housing_benefit.non_dep_deduction.amount
    return [(float(a), float(b)) for a, b in zip(p.thresholds, p.amounts)]


ADD = "housing_costs_minimum_guarantee_addition"
LIST = ["pension_credit", "guarantee_credit", "savings_credit", "minimum_guarantee", "housing_benefit", "universal_credit", "council_tax_reduction", "child_benefit", "income_support", "jsa_income", "esa_income", "working_tax_credit", "child_tax_credit", "household_net_income", "household_benefits", "winter_fuel_allowance", "winter_fuel_payment", "income_tax", "tv_licence", "hbai_household_net_income", "housing_benefit_non_dep_deductions", "severe_disability_minimum_guarantee_addition"]

from policyengine_uk.tests.test_zz_reader_digest import plain, arrays


@pytest.mark.parametrize("year", [2015, 2018, 2022, 2024, 2026, 2029])
def test_order(year):
    r = random.Random(year * 13)
    homes = [draw(r, year) for _ in range(40)]
    names = [ADD] + LIST
    base = arrays(build(homes, year), year, names)
    bad = []
    for first in names[1:]:
        order = [first] + [n for n in reversed(names) if n != first]
        got = arrays(build(homes, year), year, order)
        bad += [f"{first} first moves {n} by {np.abs(got[n] - base[n]).max():.2f}" for n in names if np.abs(got[n] - base[n]).max() > 0.005]
    none = arrays(build(homes, year, costs=False), year, names)
    fall = [f"{n} falls {(none[n] - base[n]).max():.2f} at {int((none[n] - base[n]).argmax())}" for n in ("pension_credit", "guarantee_credit", "savings_credit", "minimum_guarantee", "household_net_income") if (none[n] - base[n]).max() > 0.01]
    for h in homes[::2]:
        for u in h["units"]:
            u["unit"].pop(COST, None)
    for h in homes:
        for u in h["units"]:
            for p in u["people"]:
                p.pop(X, None)
    mixed = build(homes, year)
    a = arrays(mixed, year, names)
    clean = [{**h, "units": [{**u, "unit": {k: v for k, v in u["unit"].items() if k != COST}} for u in h["units"]]} for h in homes]
    b = arrays(build(clean, year), year, names)
    size = {"p": sum(len(u["people"]) for h in homes for u in h["units"]), "b": sum(len(h["units"]) for h in homes), "h": len(homes)}
    owner = {size["p"]: [j for j, h in enumerate(homes) for u in h["units"] for _ in u["people"]], size["b"]: [j for j, h in enumerate(homes) for u in h["units"]], size["h"]: list(range(len(homes)))}
    leak = [n for n in names if np.abs(a[n] - b[n])[np.array(owner[len(a[n])]) % 2 == 0].max() > 0.005]
    # Two years in one simulation, either way round.
    both = []
    if year < 2030:
        for first, second in ((year, year + 1), (year + 1, year)):
            sim = build(homes, year)
            for h in ():
                pass
            sim.calculate("pension_credit", first)
            got = np.asarray(sim.calculate("pension_credit", second), dtype=float)
            both.append((second, got))
        alone = {y: np.asarray(build(homes, year).calculate("pension_credit", y), dtype=float) for y in (year, year + 1)}
        both = [f"year {y} moves {np.abs(g - alone[y]).max():.2f}" for y, g in both if np.abs(g - alone[y]).max() > 0.005]
    pytest.fail(f"{year}: {len(names) - 1} orders; bad {bad[:12]}; falls {fall}; leak {leak}; years {both}", pytrace=False)

