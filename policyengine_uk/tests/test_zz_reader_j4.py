"""Throwaway probe table. Not for merging."""
import copy
import numpy as np
import pytest
from policyengine_uk import Simulation

P = "cost_of_living_means_tested_payment"
AW = ["universal_credit", "pension_credit", "child_tax_credit", "working_tax_credit", "esa_income", "income_support", "jsa_income"]
L = []


def b(x, y):
    return {k: v for k, v in ((2022, x), (2023, y)) if v is not None}


def sim(people, units, home=None, **o):
    names = list(people)
    if not isinstance(units, list):
        units = [units]
    if len(units) == 1:
        units[0].setdefault("members", names)
    return Simulation(
        situation={
            "people": copy.deepcopy(people),
            "benunits": {f"u{i}": u for i, u in enumerate(copy.deepcopy(units))},
            "households": {"h": {"members": names, **(home or {})}},
        }, **o)


def row(name, *a, extra=(), **k):
    try:
        s = sim(*a, **k)
        pay = np.asarray(s.calculate(P, 2023), float).round(2).tolist()
        t = []
        for y in (2022, 2023):
            t.append("/".join(f"{v[:3]}{np.asarray(s.calculate(v, y), float).round(1).tolist()}" for v in AW if np.asarray(s.calculate(v, y)).any()))
        e = [f"{v}={np.asarray(s.calculate(v, 2023), float).round(3).tolist()}" for v in extra]
        L.append(f"{name}: COLP {pay} | 22 {t[0]} | 23 {t[1]} {' '.join(e)}")
    except Exception as x:
        L.append(f"{name}: ERROR {type(x).__name__} {str(x)[:150]}")


F = lambda v: {2022: v, 2023: v}


def test_one():
    # L1 marginal rate: self-employed lone parent, award in 2022-23 only
    ch = {"age": {2022: 7, 2023: 8}}
    par = {"age": {2022: 34, 2023: 35}, "child_tax_credit_reported": F(1)}
    u = {"would_claim_uc": F(False)}
    x = ["marginal_tax_rate", "marginal_tax_rate_wrt_employer_cost", "household_net_income", "cliff_gap"]
    row("L1a selfemp 20000/35000 no pay entered", {"p": {**par, "self_employment_income": b(20000, 35000)}, "c": ch}, u, extra=x[:3])
    row("L1b same, pay 0 entered both years", {"p": {**par, "self_employment_income": b(20000, 35000), "employment_income": F(0)}, "c": ch}, u, extra=x[:3])
    row("L1c couple, only A's pay entered 20000/35000", {"p": {**par, "employment_income": b(20000, 35000)}, "q": {"age": {2022: 34, 2023: 35}}, "c": ch}, u, extra=x[:3])
    row("L1d couple, B pay 0 entered both", {"p": {**par, "employment_income": b(20000, 35000)}, "q": {"age": {2022: 34, 2023: 35}, "employment_income": F(0)}, "c": ch}, u, extra=x[:3])
    row("L1e pensioner pension 8200/12000 no pay", {"p": {"age": {2022: 74, 2023: 75}, "private_pension_income": b(8200, 12000)}}, {}, extra=x[:3])


def test_two():
    ch = {"age": {2022: 7, 2023: 8}}
    # L2 another family's entered award for 2022 only
    fam = lambda n, pay, **k: {f"p{n}": {"age": {2022: 34, 2023: 35}, "employment_income": pay}, f"c{n}": ch}
    pp = {**fam(1, F(5000)), **fam(2, F(8000))}
    u1 = {"members": ["p1", "c1"]}
    u2 = {"members": ["p2", "c2"]}
    row("L2a two UC families, nothing else", pp, [u1, u2])
    row("L2b family 1 has universal_credit {2022: 3000}", pp, [{**u1, "universal_credit": {2022: 3000}}, u2])
    row("L2c the same, order swapped", pp, [u2, {**u1, "universal_credit": {2022: 3000}}])
    pt = {"p1": {"age": {2022: 34, 2023: 35}, "employment_income": F(20000), "child_tax_credit_reported": F(1)}, "c1": ch, "p2": {"age": {2022: 34, 2023: 35}, "employment_income": F(20000), "child_tax_credit_reported": F(1)}, "c2": ch}
    w = {"would_claim_uc": F(False)}
    row("L2d family 1 has child_tax_credit {2022: 2000}, both on CTC", pt, [{**u1, **w, "child_tax_credit": {2022: 2000}}, {**u2, **w}])
    row("L2e family 1 has pension_credit {2022: 0}; other pensioner", {"a": {"age": {2022: 74, 2023: 75}, "private_pension_income": F(5000)}, "b": {"age": {2022: 74, 2023: 75}, "private_pension_income": F(5000)}}, [{"members": ["a"], "pension_credit": {2022: 500}}, {"members": ["b"]}])
    # L3 axes
    ax = [[{"name": "employment_income", "min": 60000, "max": 70000, "count": 2, "period": "2023", "index": 1}]]
    def axes(name, p1, p2):
        try:
            s = Simulation(situation={"people": {"p": p1, "q": p2, "c": ch}, "benunits": {"f": {"members": ["p", "q", "c"], "would_claim_uc": F(False)}}, "households": {"h": {"members": ["p", "q", "c"]}}, "axes": ax})
            L.append(f"{name}: COLP {np.asarray(s.calculate(P, 2023), float).tolist()} CTC22 {s.calculate('child_tax_credit', 2022).round(1).tolist()} CTC23 {s.calculate('child_tax_credit', 2023).round(1).tolist()}")
        except Exception as x:
            L.append(f"{name}: ERROR {type(x).__name__} {str(x)[:150]}")
    axes("L3a axes on q's 2023 pay, p has 22+23 pay", {"age": {2022: 34, 2023: 35}, "employment_income": F(10000), "child_tax_credit_reported": F(1)}, {"age": {2022: 34, 2023: 35}, "employment_income": {2023: 60000}})
    row("L3b no axes, same", {"p": {"age": {2022: 34, 2023: 35}, "employment_income": F(10000), "child_tax_credit_reported": F(1)}, "q": {"age": {2022: 34, 2023: 35}, "employment_income": {2023: 60000}}, "c": ch}, {"would_claim_uc": F(False)})


def test_three():
    # L4 pensioner who reached 66 on 1 Dec 2022, capital 20,000
    for nm, x in {
        "a ages 65/66 + dob 19561201": {"age": {2022: 65, 2023: 66}, "date_of_birth": F(19561201)},
        "b age 2023 only + dob 2023": {"age": {2023: 66}, "date_of_birth": {2023: 19561201}},
        "c age 2023 only": {"age": {2023: 66}},
        "d ages 66/67": {"age": {2022: 66, 2023: 67}},
    }.items():
        for cap in (2000, 20000):
            row(f"L4{nm} cap {cap}", {"p": {**x, "private_pension_income": F(6000)}}, {"benunit_reported_capital": F(cap)})
    # born 1 Dec 2022, child; UC family
    row("L4e only child born 1 Jan 2023, lone parent pay 20000 no rent", {"p": {"age": {2022: 29, 2023: 30}, "employment_income": F(16000)}, "c": {"age": {2023: 0}, "date_of_birth": {2023: 20230101}}}, {})
    row("L4f lone young person 18 in 2023, 17 in 2022", {"p": {"age": {2022: 17, 2023: 18}, "employment_income": F(1000)}}, {})
    # L5 partner's pay known for 2023 only, childcare
    kids = {"c1": {"age": {2022: 2, 2023: 3}, "childcare_expenses": F(9000)}, "c2": {"age": {2022: 3, 2023: 4}, "childcare_expenses": F(9000)}}
    for pa in (30000, 34000, 38000, 42000):
        for nm, pb in {"both": F(12000), "2023 only": {2023: 12000}}.items():
            row(f"L5 couple A {pa} both years, B 12000 {nm}, childcare 18000", {"a": {"age": {2022: 34, 2023: 35}, "employment_income": F(pa)}, "b": {"age": {2022: 34, 2023: 35}, "employment_income": pb}, **kids}, {})


def test_four():
    for pay in (18000, 20000, 22000):
        for nm, ls in {"both": F(-6000), "2023 only": {2023: -6000}}.items():
            row(f"L5n UC lone parent pay {pay} self-emp loss 6000 {nm}", {"p": {"age": {2022: 34, 2023: 35}, "employment_income": F(pay), "self_employment_income": ls}, "c": {"age": {2022: 7, 2023: 8}}}, {})
    for nm, ls in {"both": F(5000), "2023 only": {2023: 5000}}.items():
        row(f"L5t CTC pay 27000 trading_loss 5000 {nm}", {"p": {"age": {2022: 34, 2023: 35}, "employment_income": F(27000), "trading_loss": ls, "child_tax_credit_reported": F(1)}, "c": {"age": {2022: 7, 2023: 8}}}, {"would_claim_uc": F(False)})
    # L6 award of 1 to 26 pounds in 2022-23
    for pay in (25370, 25400, 25420, 25440, 25480, 25493):
        row(f"L6 CTC pay {pay}/29000", {"p": {"age": {2022: 34, 2023: 35}, "employment_income": b(pay, 29000), "child_tax_credit_reported": F(1)}, "c": {"age": {2022: 7, 2023: 8}}}, {"would_claim_uc": F(False)})
    # L7 benefits that count as income, entered for 2023 alone
    for nm, v in {"both, own rates": b(4541, 5000), "2023 only": {2023: 5000}}.items():
        row(f"L7 PC pension 4800/5280, iidb_reported {nm}", {"p": {"age": {2022: 74, 2023: 75}, "private_pension_income": b(4800, 5280), "iidb_reported": v}}, {})
        row(f"L7 PC sda_reported {nm}", {"p": {"age": {2022: 74, 2023: 75}, "private_pension_income": b(4800, 5280), "sda_reported": v}}, {})
        row(f"L7 UC single pension 0, iidb {nm}", {"p": {"age": {2022: 44, 2023: 45}, "private_pension_income": b(0, 0), "iidb_reported": {k: z * .84 for k, z in v.items()}}}, {})
    for nm, v in {"both": b(10000, 15000), "2023 only": {2023: 15000}}.items():
        row(f"L7c UC single pension 2600/2700, uc_reported_capital {nm}", {"p": {"age": {2022: 44, 2023: 45}, "private_pension_income": b(2600, 2500)}}, {"uc_reported_capital": v})
    # moves between nations
    for nm, h in {"both entered": {"country": {2022: "ENGLAND", 2023: "SCOTLAND"}, "region": {2022: "LONDON", 2023: "SCOTLAND"}}, "region 2023 only": {"country": {2022: "ENGLAND", 2023: "SCOTLAND"}, "region": {2023: "SCOTLAND"}}, "region only": {"region": {2022: "LONDON", 2023: "SCOTLAND"}}}.items():
        row(f"M {nm}", {"p": {"age": {2022: 34, 2023: 35}, "employment_income": F(5000)}}, {}, {**h, "rent": F(6000)})


@pytest.fixture(autouse=True)
def show():
    L.clear()
    yield
    pytest.fail("\n".join(L), pytrace=False)
