"""Throwaway: Northern Ireland PIP supplement against sums done by hand from the regulations."""
import math
from fractions import Fraction as F
import numpy as np
import pytest
from policyengine_uk import Simulation

PAY = "ni_pip_supplementary_payment"
MAX = {2015: 0, 2016: 38, 2017: 53, 2018: 53, 2019: 52, 2020: 0, 2021: 10, 2027: 52, 2028: 0}

def test_carry():
    out = []
    def one(tag, weeks, order=(2025, 2026, 2027, 2028), extra=None, reform=None, only_first_region=False):
        ys = sorted(weeks)
        p = {"age": {ys[0]: 40}, "pre_transfer_dla_weekly": {ys[0]: 139.75}, "pip": {ys[0]: 82.30 * 52},
             "pip_at_reassessment_weekly": {ys[0]: 82.30}, "ni_pip_supplementary_payment_weeks": weeks}
        p.update(extra or {})
        s = Simulation(situation={"people": {"p": p}, "benunits": {"b": {"members": ["p"]}},
                       "households": {"h": {"members": ["p"], "region": {y: "NORTHERN_IRELAND" for y in range(2015, 2030)}}}}, reform=reform)
        out.append(f"{tag}: " + " ".join(f"{y}:{float(s.calculate(PAY, y)[0]):.2f}(w{int(s.calculate('ni_pip_supplementary_payment_weeks', y)[0])})" for y in order))
        return s
    one("52 in 2025 only", {2025: 52})
    one("26 in 2025 only", {2025: 26})
    one("26 in 2025 + 26 in 2026", {2025: 26, 2026: 26})
    one("10 in 2025 + 42 in 2026", {2025: 10, 2026: 42})
    one("same, 2027 first", {2025: 10, 2026: 42}, order=(2027, 2026, 2025, 2028))
    one("10,42,0", {2025: 10, 2026: 42, 2027: 0})
    one("12 in 2023 + 40 in 2024", {2023: 12, 2024: 40}, order=(2023, 2024, 2025, 2026, 2027))
    one("2020:52 2021:10", {2020: 52, 2021: 10}, order=(2020, 2021, 2022))
    one("2021:54 2022:43", {2021: 54, 2022: 43}, order=(2021, 2022, 2023))
    one("2026 only 52", {2026: 52}, order=(2024, 2025, 2026))
    s = one("agg", {2025: 52}, order=(2025,)); z = one("agg0", {2025: 0}, order=(2025,))
    for v in ("household_net_income", "pre_budget_change_household_net_income", "household_benefits", "gov_spending", "hbai_benefits", "hbai_household_net_income", "government_spending", "gov_balance"):
        try: out.append(f"AGG {v} {float(s.calculate(v, 2025)[0]) - float(z.calculate(v, 2025)[0]):.2f}")
        except Exception as e: out.append(f"AGG {v} {type(e).__name__}")
    r = {"gov.contrib.benefit_uprating.all": {"2015-01-01.2035-12-31": 0.1}}
    s = one("upr", {2025: 52}, order=(2025,), reform=r); z = one("upr0", {2025: 0}, order=(2025,), reform=r)
    out.append(f"UPR household_benefits {float(s.calculate('household_benefits', 2025)[0]) - float(z.calculate('household_benefits', 2025)[0]):.2f}")
    pytest.fail("\n" + "\n".join(out))

@pytest.mark.parametrize("part", [0, 1])
def test_oracle(part):
    out = []; tot = bad = paid = 0
    for year in list(range(2015, 2029))[part::2]:
        rng = np.random.default_rng(year); P, B, H, want = {}, {}, {}, []
        for i in range(400):
            k = f"p{i}"; dla = int(rng.integers(0, 19000)); pip = int(rng.choice([0, dla - 1000, dla - 999, dla - 1001, int(rng.integers(0, 19000))]))
            pip = max(pip, 0); cur = int(rng.integers(0, 19000)); w = int(rng.integers(-3, 60)); prev = int(rng.choice([0, 0, 1, 26, 52, 53, 54, -2]))
            reg = str(rng.choice(["NORTHERN_IRELAND"] * 4 + ["LONDON", "WALES", "SCOTLAND"])); given = rng.random() < .8
            d = {"age": {year: int(rng.integers(16, 90))}, "pre_transfer_dla_weekly": {year: dla / 100}, "ni_pip_supplementary_payment_weeks": {year - 1: prev, year: w}}
            d["pip"] = {year: cur / 100 * 52 if given else pip / 100 * 52}
            if given: d["pip_at_reassessment_weekly"] = {year: pip / 100}
            P[k] = d; H[k] = {"members": [k], "region": {year: reg}}; B[k] = {"members": [k]}
            loss = dla - pip; wk = max(0, min(w, MAX.get(year, 53), 53 - max(0, min(prev, 53))))
            want.append(F(math.floor(F(3, 4) * loss) * wk, 100) if reg == "NORTHERN_IRELAND" and pip > 0 and loss >= 1000 and year > 2015 else F(0))
        got = Simulation(situation={"people": P, "benunits": B, "households": H}).calculate(PAY, year)
        for i, (g, x) in enumerate(zip(got, want)):
            tot += 1; paid += x > 0
            if abs(float(g) - float(x)) > .005:
                bad += 1
                if bad < 12: out.append(f"BAD {year} {i} got {float(g):.2f} want {float(x):.2f} {P[f'p{i}']}")
    pytest.fail(f"\nORACLE part{part} people={tot} paid={paid} bad={bad}\n" + "\n".join(out))
