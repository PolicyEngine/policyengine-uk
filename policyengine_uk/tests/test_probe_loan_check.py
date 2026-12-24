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


@pytest.mark.parametrize("y", [2023, 2024, 2025, 2026, 2027, 2031, 2035])
def test_against_fractions(y):
    rnd = random.Random(y)
    base = sim(pays(1), y).tax_benefit_system.parameters
    caps = base.gov.hmrc.student_loans.interest_rates
    for k in range(12):
        rpi = 0.07 if k == 1 else 0.0775 if k == 2 else round(rnd.choice([rnd.uniform(0.03, 0.09), 0.079, 0.0775, 0.06, -0.01, 0.05]), 4)
        add = [0.03, 0.0, 0.03, 0.01][k % 4]
        mcap = rnd.choice([None, 0.07, 0.065])
        ref = {f"{R}.rpi_to_march": {str(y): rpi}, f"{R}.plan_2.additional_rate": {str(y): add}}
        if mcap:
            ref[f"{R}.market_rate_cap"] = {str(y): mcap}
        v = [rnd.randint(2000000, 6000000) / 100 for _ in range(60)] + [0, 29385, 29385.01, 27295, 27295.01, 28470, 28470.01]
        pp0 = base(y).gov.hmrc.student_loans
        L0, H0 = float(pp0.thresholds.plan_2), float(pp0.interest_rates.plan_2.upper_threshold)
        near = {mcap} if mcap else {caps.market_rate_cap(f"{y}-{m:02d}-06") for m in range(4, 13)}
        for c in near | {0.06}:
            for t in (0, 0.001):
                if add and c != float("inf") and 0 < c + t - rpi < add:
                    e = round(L0 + (H0 - L0) * (c + t - rpi) / add, 2)
                    v += [e - 0.02, e - 0.01, e, e + 0.01, e + 0.02]
        v = [round(x, 2) for x in v]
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
