"""Made-up families, by hand from the Acts. usage: zz_check.py MODE OUT"""
import json
import random
import sys
from fractions import Fraction as F

import numpy as np

YEARS = range(2016, 2025)
# Contributory ESA a week: main, under 25 in the assessment phase, support, work-related.
ESA = {2016: (73.10, 57.90, 36.20, 29.05), 2017: (73.10, 57.90, 36.55, 0), 2018: (73.10, 57.90, 37.65, 0), 2019: (73.10, 57.90, 38.55, 0), 2020: (74.35, 58.90, 39.20, 0), 2021: (74.70, 59.20, 39.40, 0), 2022: (77.00, 61.05, 40.60, 0), 2023: (84.80, 67.20, 44.70, 0), 2024: (90.50, 71.70, 47.70, 0)}
CARE = {2016: 62.10, 2017: 62.70, 2018: 64.60, 2019: 66.15, 2020: 67.25, 2021: 67.60, 2022: 69.70, 2023: 76.75, 2024: 81.90}
# Days, basic, couple, 30 hours, child, family, threshold, Child Tax Credit's own.
TC = {y: (365, 1960, 2010, 810, 2780, 545, 6420, 16105) for y in (2016, 2017, 2018)}
TC[2019] = (366, 1960, 2010, 810, 2780, 545, 6420, 16105)
TC[2020] = (365, 3040, 2045, 825, 2830, 545, 6530, 16385)
TC[2021] = (365, 2005, 2060, 830, 2845, 545, 6565, 16480)
TC[2022] = (365, 2070, 2125, 860, 2935, 545, 6770, 17005)
TC[2023] = (366, 2280, 2340, 950, 3235, 545, 7455, 18725)
TC[2024] = (365, 2435, 2500, 1015, 3455, 545, 7955, 19995)
CUR, PRE, REL, APP = (f"tax_credits_{x}_income" for x in ("current_year", "previous_year", "relevant", "applicable"))
OUT = """esa_contrib income_tax national_insurance housing_benefit council_tax_reduction child_benefit pension_credit
income_support universal_credit carers_allowance carer_support_payment working_tax_credit child_tax_credit student_loan_repayment
tax_free_childcare targeted_childcare_entitlement household_benefits household_tax household_net_income""".split()
f2 = lambda x: F(str(x))


def esa_award(a, y):
    """SI 2013/379 regs 62, 67; half the weekly pension over £85, whole pence."""
    if not a.get("_w"):
        return F(0)
    main, young, sup, wra = map(f2, ESA[y])
    off = F(int(max(f2(a["_p"]) - 85, 0) * 100 / 2), 100)
    s, w, first = a["_w"]
    return s * max(main + sup - off, 0) + w * max(main + wra - off, 0) + first * max((main if a["age"] >= 25 else young) - off, 0)


def income_now(fam, y, law=True):
    """SI 2002/2006 reg 3: law: with the award due. Otherwise with the reported one."""
    step1 = other = off = F(0)
    for a in fam["adults"]:
        g = lambda k: f2(a.get(k, 0))
        esa = esa_award(a, y) if law and a.get("_w") else g("esa_contrib_reported")
        step1 += g("private_pension_income") + g("savings_interest_income")
        other += g("employment_income") + g("self_employment_income") + esa
        if a.get("would_claim_carers_allowance"):  # SI 1979/597 reg 4: the balance only
            other += max(52 * f2(CARE[y]) - esa, 0)
        off += g("employee_pension_contributions") + g("personal_pension_contributions") + g("gift_aid") * F(5, 4)
    return max(max(step1 - 300, 0) + other - off, 0)


def compare(now, last):
    """TCA 2002 s.7(3)(a) to (d), each branch as written; £2,500 both ways."""
    d = 2500
    if now > last:
        return last if now - last <= d else now - d
    return last if last - now <= d else now + d


def award(fam, y, relevant):
    """SI 2002/2008 regs 7, 8, 9: (working, child) in pounds."""
    days, basic, two, thirty, child, family, low, own = TC[y]
    up = lambda x: -(-x * 100 // days) * days
    works = any(a.get("hours_worked") for a in fam["adults"])
    W = up(basic) + up(two) + up(thirty) if works else 0
    C = up(family) + len(fam["kids"]) * up(child) if fam["kids"] else 0
    i = int(relevant * 100)  # rounded down to the penny
    cut = lambda t: max(i - t, 0) * 41 // 100
    w = max(W - cut(low * 100), 0)
    t = own * 100
    if W:
        k = low * 100
        need = k + -(-W * 100 // 41)  # lowest income with no working tax credit
        assert (need - k) * 41 // 100 >= W > (need - 1 - k) * 41 // 100
        t = max(t, need)
    c = max(C - cut(t), 0)
    if w + c < 2600:
        return 0.0, 0.0
    return w / 100, c / 100


def family(r, y, plain=False):
    age = r.randint(23, 60)
    sick = {"age": age}
    if not plain:
        g = r.choice("ssswwa")
        first = r.choice([0, 0, 13])
        p = r.choice([0, 0, 0, 0, 60, 85, 105, 200.35, 400])
        sick.update(_w={"s": (52 - first, 0, first), "w": (0, 52 - first, first), "a": (0, 0, 52)}[g], _p=p)
        if p:
            sick["private_pension_income"] = round(52 * p, 2)
        if p == 0 and g == "s" and age >= 26 and r.random() < 0.3:
            sick["esa_contrib_reported"] = r.choice([1000, 3000, 9000])
    elif r.random() < 0.3:
        sick["esa_contrib_reported"] = 3801.20
    if r.random() < 0.3:
        sick.update(care_hours=40, cares_for_severely_disabled_person=True, would_claim_carers_allowance=True)
    if r.random() < 0.2:
        sick["savings_interest_income"] = r.choice([100, 450, 900])
    adults = [sick]
    if r.random() < 0.75:
        q = {"age": min(max(age + r.randint(-6, 6), 25), 60)}
        if r.random() < 0.88:
            q["employment_income" if r.random() < 0.8 else "self_employment_income"] = r.randint(20, 260) * 100 + r.choice([0, 0.37])
            q.update(hours_worked=1600, working_tax_credit_reported=1)
            if r.random() < 0.35:
                q["gift_aid"] = r.choice([80, 400, 1000])
            if r.random() < 0.35 and "employment_income" in q:
                q["employee_pension_contributions"] = r.choice([150, 700, 1600])
            if r.random() < 0.2:
                q["personal_pension_contributions"] = r.choice([240, 900])
        elif r.random() < 0.6:
            q.update(care_hours=40, cares_for_severely_disabled_person=True, would_claim_carers_allowance=True)
        adults.append(q)
    n = r.choice([1, 1, 2]) if not any(a.get("hours_worked") for a in adults) else r.choice([0, 0, 1, 2])
    kids = [{"age": r.randint(8, max(8, min(15, min(a["age"] for a in adults) - 17)))} for _ in range(n)]
    if kids:
        sick["child_tax_credit_reported"] = 1
    fam = dict(adults=adults, kids=kids, plain=plain)
    now = income_now(fam, y)
    was = income_now(fam, y, False)
    last = max(float(r.choice([F(0), was, was, was, was - 1500, was - 6000, was + 1000, was + 2500, was + 7000, now, now - 2500, now - 2501])), 0)
    fam["last"] = round(last, 2)
    k = r.random()
    fam["entry"] = {PRE: fam["last"]} if k < 0.62 else {PRE: -1} if k < 0.7 else {}
    return fam


def draw():
    import os
    r = random.Random(int(os.environ["SEED"]))
    res = []
    for n in range(290):
        y = YEARS[n % 9]
        fams = [family(r, y)]
        alone = n >= 245
        if not alone and r.random() < 0.4:
            fams.append(family(r, y, plain=r.random() < 0.3))
            r.shuffle(fams)
        if alone:
            fams[0]["entry"][[CUR, REL, APP][n % 3]] = r.randint(30, 200) * 100
        res.append(dict(y=y, alone=alone, nation=r.choice(["ENGLAND", "ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]), rent=r.choice([0, 0, 6000]), fams=fams))
    return res


def wanted(fam, y, truth):
    """(relevant, income tested) by hand; truth: with last year's real income."""
    e = fam["entry"]
    law = truth or e.get(PRE, -1) >= 0
    now = f2(e[CUR]) if CUR in e else income_now(fam, y, law)
    rel = compare(now, f2(fam["last"])) if law else now
    if REL in e:
        rel = f2(e[REL])
    return rel, f2(e.get(APP, rel))


def build(y, chosen, mode, base=None):
    from policyengine_uk import Simulation

    P, B, H = {}, {}, {}
    for n, h in chosen:
        everyone = []
        for f, fam in enumerate(h["fams"]):
            names = []
            for i, a in enumerate(fam["adults"] + fam["kids"]):
                v = {k: x for k, x in a.items() if k[0] != "_"}
                if a.get("_w") and mode in ("on", "on2", "off", "unmet"):
                    s, w, first = a["_w"]
                    v.update(esa_contrib_use_assessed_award=mode != "off", esa_contrib_assessed_conditions_met=mode != "unmet", esa_contrib_assessed_support_group_weeks=s, esa_contrib_assessed_work_related_group_weeks=w, esa_contrib_assessed_assessment_phase_weeks=first, esa_contrib_assessed_weekly_pension=a["_p"])
                if mode in ("own", "ent"):
                    grp = base[f"p{n}_{f}_{i}"]
                    if a.get("_w"):
                        v["esa_contrib_reported"] = float(esa_award(a, y))
                        grp = a["_w"][0] > 0
                    v["esa_includes_support_component"] = grp
                names.append(f"p{n}_{f}_{i}")
                P[names[-1]] = {k: {y: x} for k, x in v.items()}
            e = dict(fam["entry"])
            if mode in ("own", "ent"):
                e = {APP: float(wanted(fam, y, mode == "own")[1])} if APP in e else {REL: float(wanted(fam, y, mode == "own")[0])}
            B[f"b{n}_{f}"] = {"members": names, "partners_care_for_same_severely_disabled_person": {y: False}, "would_claim_uc": {y: False}, "would_claim_WTC": {y: True}, "would_claim_CTC": {y: True}, "would_claim_council_tax_reduction": {y: True}, **{k: {y: x} for k, x in e.items()}}
            everyone += names
        H[f"h{n}"] = {"members": everyone, "country": {y: h["nation"]}, "council_tax": {y: 1200}, "rent": {y: h["rent"]}, "tenure_type": {y: "RENT_FROM_COUNCIL" if h["rent"] else "OWNED_OUTRIGHT"}, "savings": {y: 0}}
        if h["rent"]:
            P[f"p{n}_0_0"]["housing_benefit_reported"] = {y: 1}
    return Simulation(situation={"people": P, "benunits": B, "households": H})


def general(r, y, n):
    """A home for the comparison without the calculation: every kind of family."""
    couple = r.random() < 0.5
    age = r.randint(19, 80)
    people = []
    for i in range(1 + couple):
        a = {"age": max(18, age + r.randint(-5, 5))}
        k = r.choice(["pay", "pay", "self", "esa", "none", "care", "loan", "loss"])
        a.update({"pay": {"employment_income": r.randint(1, 70) * 1000, "hours_worked": 1700, "working_tax_credit_reported": 1}, "self": {"self_employment_income": r.randint(1, 30) * 1000, "hours_worked": 1700, "working_tax_credit_reported": 1}, "esa": {"esa_contrib_reported": r.choice([2000, 5700])}, "none": {}, "care": {"care_hours": 40, "cares_for_severely_disabled_person": True, "would_claim_carers_allowance": True}, "loan": {"student_loan_plan": "PLAN_2", "employment_income": 38000}, "loss": {"trading_loss": 1500, "employment_income": 9000}}[k])
        if a["age"] >= 67:
            a["state_pension"] = 9000
        if r.random() < 0.2:
            a["gift_aid"] = 300
        if r.random() < 0.2:
            a["private_pension_income"] = 5200
        if r.random() < 0.15:
            a["is_disabled_for_benefits"] = True
        people.append(a)
    kids = [{"age": r.randint(0, 17)} for _ in range(r.choice([0, 0, 1, 2, 3]))]
    uc = r.random() < 0.4
    if not uc and kids:
        people[0]["child_tax_credit_reported"] = 1
    b = {"would_claim_uc": uc}
    if r.random() < 0.5:
        b[PRE] = r.choice([0, 9000, 16000, 30000, -1])
    return dict(people=people, kids=kids, b=b, rent=r.choice([0, 7000]), nation=r.choice(["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]))


def every(mode, res):
    """200 general homes: every yearly variable of the base, compared bit for bit."""
    from policyengine_uk import Simulation

    r = random.Random(77_3575)
    names = json.load(open("names.json"))
    for y in (2016, 2019, 2023, 2025):
        P, B, H = {}, {}, {}
        for n in range(50):
            h = general(r, y, n)
            ms = []
            for i, a in enumerate(h["people"] + h["kids"]):
                v = dict(a)
                adult = i < len(h["people"])
                if adult and n % 2 == 0 and mode == "off":
                    v.update(esa_contrib_use_assessed_award=False, esa_contrib_assessed_conditions_met=True, esa_contrib_assessed_support_group_weeks=52, esa_contrib_assessed_weekly_pension=0)
                if adult and n % 2 == 1 and mode == "on":
                    v.update(esa_contrib_use_assessed_award=True, esa_contrib_assessed_conditions_met=n % 4 == 1, esa_contrib_assessed_support_group_weeks=30 if n % 4 == 1 else 52)
                P[f"p{n}_{i}"] = {k: {y: x} for k, x in v.items()}
                ms.append(f"p{n}_{i}")
            B[f"b{n}"] = {"members": ms, **{k: {y: x} for k, x in h["b"].items()}}
            H[f"h{n}"] = {"members": ms, "country": {y: h["nation"]}, "council_tax": {y: 1300}, "rent": {y: h["rent"]}, "tenure_type": {y: "RENT_PRIVATELY" if h["rent"] else "OWNED_OUTRIGHT"}}
        sim = Simulation(situation={"people": P, "benunits": B, "households": H})
        for v in names:
            try:
                x = np.asarray(sim.calculate(v, y))
                res[f"{y} {v}"] = x.astype(str).tolist() if x.dtype.kind not in "biuf" else [float(q) for q in x]
            except Exception as e:
                res[f"{y} {v}"] = type(e).__name__


def main(mode, out):
    import policyengine_uk

    res = {"_file": policyengine_uk.__file__, "fam": {}, "home": {}, "every": {}}
    hs = draw()
    groups = [(y, [(n, h) for n, h in enumerate(hs) if h["y"] == y and not h["alone"]]) for y in YEARS] + [(h["y"], [(n, h)]) for n, h in enumerate(hs) if h["alone"]]
    for y, chosen in groups:
        base = None
        if mode in ("own", "ent"):
            b = build(y, chosen, "base")
            base = dict(zip([f"p{n}_{f}_{i}" for n, h in chosen for f, fam in enumerate(h["fams"]) for i in range(len(fam["adults"] + fam["kids"]))], [bool(x) for x in b.calculate("esa_includes_support_component", y)]))
        sim = build(y, chosen, mode, base)
        units = [f"{n}.{f}" for n, h in chosen for f in range(len(h["fams"]))]
        fam = lambda: [res["fam"].setdefault(u, {}).__setitem__(v, float(x)) for v in (REL, CUR, APP, "working_tax_credit", "child_tax_credit") for u, x in zip(units, sim.calculate(v, y).tolist())]
        if mode == "on2":
            fam()
        for v in OUT:
            for (n, _), x in zip(chosen, sim.calculate(v, y, map_to="household").tolist()):
                res["home"].setdefault(str(n), {})[v] = float(x)
        if mode != "on2":
            fam()
        for v in ("esa_contrib", "carers_allowance", "carer_support_payment"):
            for u, x in zip(units, sim.calculate(v, y, map_to="benunit").tolist()):
                res["fam"][u][v] = float(x)
    json.dump(res, open(out, "w"))


if __name__ == "__main__":
    main(*sys.argv[1:])
