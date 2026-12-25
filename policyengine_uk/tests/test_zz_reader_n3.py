import base64, json, random, zlib
import numpy as np
import pytest

IS_P = "income_support_severe_disability_premium"
HB_P = "housing_benefit_severe_disability_premium"
VARS = ["income_support_applicable_amount", "housing_benefit_applicable_amount",
    "housing_benefit_severe_disability_premium", "benefits_premiums",
    "housing_benefit_special_earnings_disregard_eligible", "housing_benefit",
    "income_support", "council_tax_reduction", "universal_credit", "pension_credit",
    "severe_disability_premium"]


def build(homes, year):
    s = {"people": {}, "benunits": {}, "households": {}}
    d = lambda x: {k: {year: v} for k, v in x.items()}
    for h, (fams, hh) in enumerate(homes):
        all_ = []
        for f, (people, inputs) in enumerate(fams):
            m = [f"p{h}_{f}_{i}" for i in range(len(people))]
            for n, p in zip(m, people):
                s["people"][n] = d(p)
            all_ += m
            s["benunits"][f"b{h}_{f}"] = {"members": m, **d(inputs)}
        s["households"][f"h{h}"] = {"members": all_, **d(hh)}
    return s


def adult(r, age):
    p = dict(age=age)
    x = r.random()
    if x < 0.45:
        if age >= 67:
            p["aa_category"] = r.choice(["LOWER", "HIGHER"])
        else:
            p["pip_dl_category"] = r.choice(["STANDARD", "ENHANCED"])
        if r.random() < 0.4:
            p["is_disabled_for_benefits"] = True
    elif x < 0.52:
        p["is_blind"] = True
    return p


def family(r, head, wide):
    age = r.choice([25, 38, 45, 58, 70, 80])
    people = [adult(r, age)]
    if r.random() < 0.35:
        people.append(adult(r, age - 1))
    couple = len(people)
    if r.random() < 0.3 and 38 <= age <= 58:
        people.append(dict(age=r.choice([3, 5, 11])))
        if not head and r.random() < 0.35:
            people[-1]["householder_relationship"] = "PARENT"
    if r.random() < 0.15 and 45 <= age <= 58:
        people.append(dict(age=19))
    if not head and r.random() < 0.8:
        k = r.randrange(couple)
        people[k][r.choice(["rent_paid_as_lodger", "rent_paid_as_boarder"])] = r.choice([520, 1040, 5200])
        t = r.choice(["UNKNOWN", "UNKNOWN", "COMMERCIAL", "NON_COMMERCIAL"])
        if t != "UNKNOWN":
            people[k]["householder_rent_agreement_type"] = t
        q = r.choice(["UNKNOWN", "UNKNOWN", "NOT_CLOSE_RELATIVE", "CLOSE_RELATIVE"])
        if q != "UNKNOWN":
            people[k]["householder_relationship"] = q
    inputs = {}
    if wide:
        if r.random() < 0.4:
            people[0]["employment_income"] = r.choice([1000, 5200, 9000, 20000])
        elif r.random() < 0.15:
            people[0]["self_employment_income"] = r.choice([-5000, 0, 3000])
        if r.random() < 0.15:
            people[-1]["would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"] = True
        if r.random() < 0.3:
            people[0]["income_support_reported"] = 1000
        if not head and r.random() < 0.15:
            inputs["liable_for_share_of_household_rent"] = True
        if not head and r.random() < 0.15:
            inputs["non_dependant_normally_resides_with"] = r.choice(["HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"])
        if r.random() < 0.05:
            inputs["severe_disability_premium_joint_occupier_exclusion_applies"] = True
        inputs["housing_benefit_eligible"] = r.random() < 0.7
    return people, inputs


def home(r, nations, wide):
    fams = [family(r, i == 0, wide) for i in range(r.choice([1, 2, 2, 2, 3, 3, 4]))]
    fams[0][0][0]["is_household_head"] = True
    hh = {"country": r.choice(nations)}
    if wide:
        hh["rent"] = r.choice([0, 6000, 9000])
        hh["council_tax"] = 1500
    return fams, hh


# ------------------------------------------------ the law, worked out apart
def qual(p):
    return "aa_category" in p or "pip_dl_category" in p


def oracle(fams, benefit):
    """Whether each family's premium is barred by a resident."""
    info = []
    for people, _ in fams:
        ad = [i for i, p in enumerate(people) if p["age"] >= 24]
        pay = [i for i in ad if p_rent(people[i]) > 0]
        info.append((people, ad, pay))
    out = []
    for c, (cp, cad, cpay) in enumerate(info):
        def terms(k):
            people, ad, pay = info[k]
            if not pay:
                return False, False, False
            p = people[pay[0]]
            com = p.get("householder_rent_agreement_type") != "NON_COMMERCIAL"
            rel = p.get("householder_relationship") == "CLOSE_RELATIVE"
            kid = any(x["age"] < 16 and x.get("householder_relationship") == "PARENT" for x in people)
            return True, com and not rel, com and not rel and not kid
        bar = False
        for k, (people, ad, pay) in enumerate(info):
            for i, p in enumerate(people):
                if p["age"] < 18 or qual(p) or p.get("is_blind"):
                    continue
                if k == c:
                    if i in ad:
                        continue
                    bar = True  # grown child who isn't a young person
                    continue
                mine, his = terms(c), terms(k)
                if benefit == "IS":
                    if c == 0 and his[1]:
                        continue  # 3(2A)(a), (c)
                    if k == 0 and mine[1]:
                        continue  # 3(2A)(b), (c)
                    if c and k and mine[0] and his[0] and i in ad:
                        continue  # 3(4)
                else:
                    if c == 0 and his[2] and i in ad:
                        continue  # 3(2)(e)(i), 8(1)(b)
                    if k == 0 and mine[2]:
                        continue  # 3(2)(e)(ii), (iii)
                    if c and k and mine[2] and his[2] and i in ad:
                        continue  # 3(4)
                bar = True
        out.append(bar)
    return out


def p_rent(p):
    return p.get("rent_paid_as_lodger", 0) + p.get("rent_paid_as_boarder", 0)


def test_law():
    from policyengine_uk import Simulation
    lines = []
    for year, seed in ((2015, 1), (2019, 2), (2023, 3), (2025, 4), (2025, 5), (2026, 6), (2029, 7)):
        r = random.Random(9100 + seed)
        homes = [home(r, ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"], False) for _ in range(220)]
        sim = Simulation(situation=build(homes, year))
        c = lambda v: np.asarray(sim.calculate(v, year)).astype(float)
        amount = c("severe_disability_premium_before_non_dependant_test")
        have = {"HB": c(HB_P)}
        try:
            have["IS"] = c(IS_P)
        except Exception:
            have["IS"] = c("severe_disability_premium")
        for ben in ("IS", "HB"):
            row = 0; n = due = low = high = 0; ex = []
            for fams, hh in homes:
                o = oracle(fams, ben)
                for f in range(len(fams)):
                    if not (ben == "IS" and hh["country"] == "NORTHERN_IRELAND"):
                        want = 0 if o[f] else amount[row]
                        n += 1; due += want > 0
                        got = have[ben][row]
                        if got < want - 0.01:
                            low += 1
                        if got > want + 0.01:
                            high += 1
                        if abs(got - want) > 0.01 and len(ex) < 1:
                            ex.append(f"{f} got {got:.0f} want {want:.0f} {json.dumps(fams)}"[:360])
                    row += 1
            lines.append(f"LAW {year} s{seed} {ben} n={n} due={due} low={low} high={high}")
            if low + high < 12 and year != 2023:
                lines += ["  " + e for e in ex]
    pytest.fail("\n" + "\n".join(lines[:60]))


SETS = [(y, i) for i, y in enumerate([2015, 2017, 2019, 2021, 2022, 2024, 2025, 2025, 2026, 2030])]


def wide_homes(i):
    r = random.Random(7700 + i)
    return [home(r, ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "UNKNOWN"] if i % 3 == 2 else
                 ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"], True) for _ in range(60)]


def test_wide():
    from policyengine_uk import Simulation
    out = []
    for y, i in SETS:
        kw = {}
        if i == 7:
            kw["reform"] = {"gov.dwp.disability_premia.severe_single": {"2025-01-01.2026-12-31": 100}}
        sim = Simulation(situation=build(wide_homes(i), y), **kw)
        out.append([[int(round(float(x) * 10)) for x in sim.calculate(v, y)] for v in VARS])
    b = base64.b64encode(zlib.compress(json.dumps(out, separators=(",", ":")).encode(), 9)).decode()
    pytest.fail("\n" + "\n".join(f"W{k:03d} " + b[k * 380:(k + 1) * 380] for k in range(len(b) // 380 + 1)))
