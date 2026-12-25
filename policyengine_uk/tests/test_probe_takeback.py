import random
REG = ["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def pension(year, n=250):
    r = random.Random(3472)
    P, B, H, F = {}, {}, {}, []
    for i in range(n):
        ages = r.choice([(80, 67), (76, 71), (85, 72), (78, 77), (72, 70), (68, 60), (79,), (68,)])
        m = []
        for j, a in enumerate(ages):
            k = f"a{i}_{j}"
            m.append(k)
            P[k] = {"age": {year: a}, "state_pension_reported": {year: r.choice([0, 6000, 9000, 11500])}, "private_pension_income": {year: r.choice([0, 2000, 5000, 9000, 20000])}}
        B[f"b{i}"] = {"members": m[:], "would_claim_pc": {year: True}, "would_claim_housing_benefit": {year: True}}
        son = r.random() < 0.25
        if son:
            m.append(f"s{i}")
            P[f"s{i}"] = {"age": {year: 40}, "employment_income": {year: 25000}}
            B[f"t{i}"] = {"members": [f"s{i}"], "would_claim_uc": {year: False}}
        sav, rent = r.choice([0, 0, 8000, 14000, 20000]), r.choice([0, 5000, 8000])
        H[f"h{i}"] = {"members": m, "region": {year: REG[i % 5]}, "tenure_type": {year: "RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT"}, "rent": {year: rent}, "savings": {year: sav}}
        F.append((ages, son, sav, rent, REG[i % 5]))
    return dict(people=P, benunits=B, households=H), F


def childcare(year, n=250):
    r = random.Random(3405)
    P, B, H, F = {}, {}, {}, []
    for i in range(n):
        two, m, kids = r.random() < 0.5, [], []
        for j in range(1 + two):
            m.append(f"a{i}_{j}")
            P[m[-1]] = {"age": {year: 38}, "employment_income": {year: r.choice([12000, 25000, 54000, 95000])}, "is_parent": {year: True}}
        for c in range(r.choice([1, 1, 2, 3])):
            a = r.choice([0, 1, 3, 5, 9, 10, 11, 11, 12, 15, 16])
            born = (year - a - (r.random() < 0.6)) * 10000 + r.choice([105, 505, 805, 905, 1105])
            dla = r.random() < 0.2
            k = f"c{i}_{c}"
            m.append(k)
            age = year - born // 10000 - (born % 10000 > 406)
            P[k] = {"age": {year: max(0, age)}, "date_of_birth": {year: born}, "childcare_expenses": {year: r.choice([0, 1500, 3650, 9000, 14000])}}
            if dla:
                P[k]["dla_sc_category"] = {year: "MIDDLE"}
                P[k]["is_disabled_for_benefits"] = {year: r.random() < 0.5}
            kids.append((born, age, dla))
        B[f"b{i}"] = {"members": m, "would_claim_uc": {year: r.random() < 0.4}}
        H[f"h{i}"] = {"members": m, "region": {year: REG[i % 5]}}
        F.append((two, kids, REG[i % 5]))
    return dict(people=P, benunits=B, households=H), F


import numpy as np
import pytest
from policyengine_uk import Simulation

CASES = [("P", y) for y in (2015, 2018, 2023, 2026)] + [("C", y) for y in (2016, 2017, 2023, 2026)]


@pytest.mark.parametrize("kind,year", CASES)
def test_probe(kind, year):
    sit, _ = (pension if kind == "P" else childcare)(year)
    s = Simulation(situation=sit)
    names = ("savings_credit", "housing_benefit", "household_net_income") if kind == "P" else ("tax_free_childcare", "universal_credit", "household_net_income")
    for v in names:
        x = np.asarray(s.calculate(v, year, map_to="household"), dtype=float)
        for a in range(0, len(x), 30):
            print("ROW", kind, year, v, a, ",".join(f"{z:.2f}" for z in x[a : a + 30]))
    assert False


def one(year, people, unit, home):
    w = lambda d: {k: (v if isinstance(v, list) else {year: v}) for k, v in d.items()}
    return Simulation(situation=dict(people={k: w(v) for k, v in people.items()}, benunits={k: w(v) for k, v in unit.items()}, households={"h": w(home)}))


def test_issues():
    s = one(2026, {"a": dict(age=80, private_pension_income=9000), "b": dict(age=71, private_pension_income=9000), "s": dict(age=40, employment_income=30000)},
        {"c": dict(members=["a", "b"], would_claim_pc=True, would_claim_housing_benefit=True, benunit_reported_capital=20000), "t": dict(members=["s"], would_claim_uc=False, would_claim_housing_benefit=False, benunit_reported_capital=0)},
        dict(members=["a", "b", "s"], country="ENGLAND", tenure_type="RENT_FROM_COUNCIL", rent=7200, savings=20000))
    print("ONE 3687", [(v, round(float(s.calculate(v, 2026).sum()), 2)) for v in ("savings_credit", "guarantee_credit", "housing_benefit", "household_net_income")])
    s = one(2026, {"a": dict(age=80, private_pension_income=20000), "b": dict(age=67)}, {"c": dict(members=["a", "b"], would_claim_pc=True)}, dict(members=["a", "b"], region="NORTH_WEST"))
    print("ONE 3420", [(v, round(float(s.calculate(v, 2026).sum()), 2)) for v in ("savings_credit", "guarantee_credit", "household_net_income")])
    for flag in (False, True):
        c = dict(age=11, date_of_birth=20150505, childcare_expenses=3650, is_parent=False, dla_sc_category="MIDDLE")
        if flag:
            c["is_disabled_for_benefits"] = True
        s = one(2026, {"p": dict(age=39, employment_income=54000), "c": c}, {"b": dict(members=["p", "c"], would_claim_uc=False)}, dict(members=["p", "c"], region="LONDON"))
        print("ONE 3688", flag, round(float(s.calculate("tax_free_childcare", 2026).sum()), 2))
    for y, born, age, e in ((2026, 20150406, 11, 6000), (2016, 20130601, 3, 6000)):
        s = one(y, {"p": dict(age=39, employment_income=60000), "c": dict(age=age, date_of_birth=born, childcare_expenses=e)}, {"b": dict(members=["p", "c"], would_claim_uc=False)}, dict(members=["p", "c"], region="LONDON"))
        print("ONE 3399", y, round(float(s.calculate("tax_free_childcare", y).sum()), 2))
    assert False
