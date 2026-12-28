"""A look at single cases: the description's figures, reforms and entered tax."""
import random

import numpy as np
import pytest
from test_zz_check import build

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
SC, EN = "SCOTLAND", "NORTH_EAST"
R = "gov.hmrc.income_tax.rates."


def one(x, unit=None, **home):
    return {"families": [([{"age": 45, **x}], [], {"would_claim_uc": False, **(unit or {})})], "rent": home.get("rent", 0)}


def run(designs, y, nations=(SC, EN), changes=None):
    s, _ = build(designs, y, nations)
    for h in s["households"].values():
        pass
    sim = Simulation(situation=s)
    if changes:
        ps = sim.tax_benefit_system.parameters
        for path, value in changes.items():
            node = ps.get_child(R + path)
            node.update(period=str(y), value=value)
        sim.tax_benefit_system.reset_parameter_caches()
        sim.reset_calculations()
    return sim


def show(sim, y, v="income_tax"):
    return [round(float(a), 2) for a in sim.calculate(v, y)]


def attempt(f):
    try:
        return f()
    except Exception as e:  # noqa: BLE001
        return f"STOP {type(e).__name__}: {str(e)[:150]}"


def test_probe():
    out = []
    P = {"personal_pension_contributions": 20_000, "employer_pension_contributions": 40_000}
    d16 = [one({"employment_income": 43_000}), one({"employment_income": 43_000, **P}), one({"employment_income": 40_000, "savings_interest_income": 15_000, **P}),
           one({"employment_income": 41_856, "savings_interest_income": 1_500, "personal_pension_contributions": 20_000, "employer_pension_contributions": 76_753})]
    d15 = [one({"employment_income": 42_385, **P}), one({"employment_income": 40_000, "savings_interest_income": 15_000, **P}), one({"employment_income": 43_000})]
    out.append(f"B 2016 {show(run(d16, 2016), 2016)} charge {show(run(d16, 2016), 2016, 'personal_pension_contributions_tax')}")
    out.append(f"B 2015 {show(run(d15, 2015), 2015)}")
    i17 = [one({"employment_income": 43_000, "savings_interest_income": 15_000, "personal_pension_contributions": 20_000, "employer_pension_contributions": 52_000})]
    out.append(f"B 2017 issue {show(run(i17, 2017, (SC, EN, 'WALES', 'NORTHERN_IRELAND')), 2017)}")
    sv = [one({"employment_income": 21_000, "savings_interest_income": 2_000})]
    out.append(f"B 22% savings {show(run(sv, 2016, (SC, EN, 'WALES', 'NORTHERN_IRELAND'), {'uk[0].rate': 0.22}), 2016)}")
    e = [one({"employment_income": 44_000}), one({"employment_income": 12_000, "property_income": 33_000}), one({"employment_income": 30_000, "savings_interest_income": 16_000, "gift_aid": 800}), one({"employment_income": 200_000}), one({"self_employment_income": 44_000.44}),
         one({"employment_income": 43_000, "employer_pension_contributions": 60_000}), one({"employment_income": 15_000, "savings_interest_income": 3_000, "personal_pension_contributions": 2_000})]
    S = "scotland.rates"
    reforms = {
        "none": {}, "uk basic 22": {"uk[0].rate": 0.22}, "uk limit 34000": {"uk[1].threshold": 34_000}, "sc 21/41/46": {f"{S}[1].rate": 0.21, f"{S}[3].rate": 0.41, f"{S}[4].rate": 0.46},
        "sc limit 33000": {f"{S}[3].threshold": 33_000}, "sc starter": {f"{S}[0].threshold": 0, f"{S}[0].rate": 0.19, f"{S}[1].threshold": 2_000},
        "sc intermediate": {f"{S}[2].threshold": 20_000, f"{S}[2].rate": 0.3}, "sc no higher": {f"{S}[3].rate": None}, "sc no additional": {f"{S}[4].rate": None, f"{S}[4].threshold": None},
        "sc top band": {f"{S}[5].threshold": 180_000, f"{S}[5].rate": 0.5}, "sc rate 0": {f"{S}[1].rate": 0}, "sc only basic": {f"{S}[3].rate": None, f"{S}[4].rate": None},
        "uk extra": {"uk[3].threshold": 180_000, "uk[3].rate": 0.5}, "uk no higher": {"uk[1].rate": None}, "uk only basic": {"uk[1].rate": None, "uk[2].rate": None},
        "sc all gone": {f"{S}[1].rate": None, f"{S}[3].rate": None, f"{S}[4].rate": None}, "sc rates+uk no higher": {"uk[1].rate": None, f"{S}[3].rate": 0.5},
    }
    extra = ["carers_allowance_earnings", "esa_exempt_work_earnings", "pension_credit_self_employment_deductions", "council_tax_reduction_working_age_person_earned_income", "marriage_allowance_appropriate_percentage", "uc_income_tax_on_earnings", "housing_benefit_applicable_income"]
    for y in (2015, 2016, 2017, 2025):
        for name, ch in reforms.items():
            sim = attempt(lambda: run(e, y, (SC,), ch))
            if isinstance(sim, str):
                out.append(f"R {y} {name}: {sim}")
                continue
            line = f"R {y} {name}: {attempt(lambda: show(sim, y))}"
            bad = [f"{v}={r}" for v in extra if isinstance(r := attempt(lambda: show(sim, y, v)), str)]
            tr = [attempt(lambda: show(sim, y, v)[4]) for v in extra[:5]]
            out.append(f"{line} trader {tr} {bad}"[:390])
    # Alone and with others, on five readers.
    t = [one({"self_employment_income": x}) for x in (40_000.44, 17_345.67, 23_456.78, 31_234.56, 52_345.67, 98_765.43)]
    for y in (2015, 2016, 2018, 2025):
        both = run(t, y)
        moved = [v for v in extra[:5] for k, n in enumerate((SC, EN)) if not np.array_equal(run(t, y, (n,)).calculate(v, y), both.calculate(v, y)[6 * k : 6 * k + 6])]
        out.append(f"W {y} depends on company: {moved}")
    # Housing Benefit and Income Support with tax entered.
    for y in (2015, 2016, 2017):
        r = random.Random(y)
        ds = [({"age": 70, "employment_income": 20_000, "private_pension_income": 23_000, "dividend_income": 20_000, "personal_pension_contributions": 8_000}, 1_800)] if y == 2016 else []
        pa = {2015: 10_600, 2016: 11_000, 2017: 11_500}[y]
        lim = {2015: 31_785, 2016: 32_000, 2017: 33_500}[y]
        for _ in range(45):
            pay = r.randrange(6_000, 40_000, 500)
            x = {"age": r.choice([70, 70, 50]), "employment_income": pay, "private_pension_income": max(0, pa + r.choice([31_500, lim, lim + 0.01, 31_600, r.randrange(5_000, 60_000)]) - pay)}
            if r.random() < 0.5:
                x["savings_interest_income"] = r.randrange(0, 15_000, 250)
            elif r.random() < 0.5 and y > 2015:
                x["dividend_income"] = r.randrange(0, 25_000, 250)
            if r.random() < 0.7:
                x["personal_pension_contributions"] = r.randrange(500, min(pay, 15_000), 500)
            ds.append((x, round(max(0, pay - pa) * 0.2 * r.choice([1, 1, 0.5]), 2)))
        designs = []
        for x, tax in ds:
            invested = x.get("savings_interest_income", 0) + x.get("dividend_income", 0)
            designs.append(one({**x, "weekly_hours": 25, "housing_benefit_reported": 3_000, "part_2_capital_income": invested, "part_2_capital_value": 12_000, "employment_income_tax_paid": tax}, {"would_claim_pc": False}, rent=10_400))
        sim = run(designs, y)
        for v in ("housing_benefit_applicable_income", "income_support_applicable_income", "housing_benefit"):
            x = np.asarray(sim.calculate(v, y), dtype=float)
            a, b = x[: len(designs)], x[len(designs) :]
            j = int(np.argmax(abs(a - b)))
            out.append(f"HB {y} {v} n {len(designs)} off twin {int((abs(a - b) > 0.05).sum())} worst {a[j]:.2f} v {b[j]:.2f} {ds[j]} first {a[0]:.2f} {b[0]:.2f} sum {a.sum():.2f} {b.sum():.2f}")
    # The flag entered against the country.
    s, _ = build([one({"employment_income": 43_000})], 2016, (SC, EN))
    for i, p in enumerate(s["people"].values()):
        p["pays_scottish_income_tax"] = {2016: i == 1}
    out.append(f"F {show(Simulation(situation=s), 2016)}")
    pytest.fail("\n".join(["x"] * 3 + out), pytrace=False)
