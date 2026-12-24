from fractions import Fraction as F
import random
import numpy as np
import pytest
from policyengine_uk import Simulation

R = "gov.hmrc.student_loans.interest_rates"
PLANS = ["plan_1", "plan_2", "plan_4", "plan_5", "postgraduate"]


def sim(people, y, reform=None, regions=None):
    n = len(people)
    s = {
        "people": {f"p{i}": {"age": {y: 30}, **{k: {y: v} for k, v in d.items()}} for i, d in enumerate(people)},
        "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(n)},
        "households": {f"h{i}": {"members": [f"p{i}"], **({"region": {y: regions[i]}} if regions else {})} for i in range(n)},
    }
    return Simulation(situation=s, reform=reform)


OUT = []


def show(tag, x):
    OUT.append(f"{tag} " + " ".join(f"{float(v) * 100:.6f}" for v in np.atleast_1d(x)))


def tell():
    text = "\n".join(OUT)
    OUT.clear()
    raise AssertionError(text)


def pays(*v):
    return [{"employment_income": float(x)} for x in v]


def test_reviewer():
    a = sim(pays(28750, 20000, 100000, 28751), 2024, {f"{R}.rpi_to_march": {"2024": 0.077}})
    show("R1 28750/20000/100000/28751 at 7.7%", a.calculate("plan_2_interest_rate", 2024))
    b = {f"{R}.rpi_to_march": {"2024": 0.0789995}}
    a = sim(pays(20000), 2024, b)
    for p in PLANS:
        show(f"R1b {p} 7.89995", a.calculate(f"{p}_interest_rate", 2024))
    b = {f"{R}.rpi_to_march": {"2026": 0.07}, f"{R}.plan_2.additional_rate": {"2026": 0}}
    a = sim(pays(40000, 20000, 29385, 29385.01, 0, 100000), 2026, b)
    show("R2 40000,20000,29385,29385.01,0,100000", a.calculate("plan_2_interest_rate", 2026))
    a = sim(pays(20000), 2025)
    show("R3 20000 2025", a.calculate("plan_2_interest_rate", 2025))
    a = sim(pays(40000), 2026)
    show("GOV.UK 40000 2026", a.calculate("plan_2_interest_rate", 2026))
    tell()


def test_incomes():
    y = 2024
    people = [
        {"self_employment_income": 28750.0},
        {"employment_income": 28000.10, "savings_interest_income": 749.90},
        {"private_pension_income": 28750.0},
        {"employment_income": 28000.10, "property_income": 749.90},
        {"self_employment_income": -5000.0},
        {"employment_income": 0.0},
        {"employment_income": 28386.75},
        {"employment_income": 14193.37, "self_employment_income": 14193.38},
        {"employment_income": 28386.65, "private_pension_income": 0.10},
        {"employment_income": 1e9},
        {"employment_income": 27295.0},
        {"employment_income": 49130.0},
    ]
    for rpi in (0.077, 0.0775):
        s = sim(people, y, {f"{R}.rpi_to_march": {"2024": rpi}})
        show(f"I {rpi}", s.calculate("plan_2_interest_rate", y))
    OUT.append(f"inc {s.calculate('net_income', y).tolist()}")
    s = sim([dict(d, student_loan_plan="PLAN_2") for d in people], y, {f"{R}.rpi_to_march": {"2024": 0.077}})
    show("unified", s.calculate("student_loan_interest_rate", y))
    tell()


@pytest.mark.parametrize("y", [2023, 2024, 2025, 2026, 2027, 2031, 2035])
def test_against_fractions(y):
    rnd = random.Random(y)
    base = sim(pays(1), y).tax_benefit_system.parameters
    caps = base.gov.hmrc.student_loans.interest_rates
    for k in range(6):
        rpi = round(rnd.choice([rnd.uniform(0.03, 0.09), 0.079, 0.0775, 0.06, -0.01, 0.05]), 4)
        add = rnd.choice([0.03, 0.03, 0.0, 0.01])
        mcap = rnd.choice([None, 0.07, 0.065])
        ref = {f"{R}.rpi_to_march": {str(y): rpi}, f"{R}.plan_2.additional_rate": {str(y): add}}
        if mcap:
            ref[f"{R}.market_rate_cap"] = {str(y): mcap}
        v = [rnd.randint(2000000, 6000000) / 100 for _ in range(60)] + [0, 29385, 29385.01, 27295, 27295.01, 28470, 28470.01]
        reg = [rnd.choice(["SCOTLAND", "WALES", "NORTHERN_IRELAND", "LONDON"]) for _ in v]
        s = sim(pays(*v), y, ref, reg)
        got = s.calculate("plan_2_interest_rate", y)
        P = s.tax_benefit_system.parameters
        pp = P(y).gov.hmrc.student_loans
        L, H = F(repr(float(pp.thresholds.plan_2))), F(repr(float(pp.interest_rates.plan_2.upper_threshold)))
        inc = s.calculate("net_income", y)
        want = []
        for x, stored in zip(v, inc):
            I = F(str(x)) if abs(float(stored) - x) < 0.004 else F(float(stored))
            ex = F(str(add)) * min(max((I - L) / (H - L), 0), 1)
            tot = 0
            for m in range(12):
                d = f"{y + (m > 8)}-{(m + 3) % 12 + 1:02d}-06"
                r = max(F(str(rpi)), 0) + ex
                c6 = d >= "2026-09" and d < "2027-09"
                if c6 and I > L:
                    r = min(r, F("0.06"))
                mc = mcap or caps.market_rate_cap(d)
                if mc != float("inf"):
                    mc = F(str(mc))
                    if r - mc >= (F("0.001") if d >= "2023-12" else 0):
                        r = min(r, mc)
                tot += r
            want.append(float(tot / 12))
        d = np.abs(got - np.array(want))
        i = int(d.argmax())
        assert d.max() < 1e-8, (y, rpi, add, mcap, float(L), float(H), float(d.max()), v[i], float(got[i]), want[i])


def test_reforms_and_years():
    # A caps reform that lasts, a threshold reform, a forecast RPI reform.
    s = sim(pays(20000, 40000, 100000), 2028, {f"{R}.plan_2_and_postgraduate_cap": {"2028": 0.04}})
    show("cap 4% 2028", s.calculate("plan_2_interest_rate", 2028))
    s = sim(pays(20000, 40000, 100000), 2028, {"gov.hmrc.student_loans.thresholds.plan_2": {"2028": 45000}})
    show("threshold 45000 2028", s.calculate("plan_2_interest_rate", 2028))
    s = sim(pays(20000, 40000, 100000), 2026, {"gov.economic_assumptions.yoy_growth.obr.rpi": {"2026": 0.12}})
    show("cal RPI 2026 12%", s.calculate("plan_2_interest_rate", 2026))
    s = sim(pays(40000), 2035, {"gov.economic_assumptions.yoy_growth.obr.rpi": {"2026": 0.12}})
    t = sim(pays(40000), 2035)
    show("2035 reform/base", [s.calculate("plan_2_interest_rate", 2035)[0], t.calculate("plan_2_interest_rate", 2035)[0]])
    for y in range(2015, 2029):
        s = sim(pays(20000, 40000, 100000), y)
        show(f"base {y}", np.concatenate([s.calculate(f"{p}_interest_rate", y) for p in PLANS]))
    tell()
