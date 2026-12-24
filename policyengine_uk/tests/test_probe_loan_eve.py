"""Throwaway: exact fractions against the model."""
import random
from fractions import Fraction as Fr
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.system import system
P = "gov.hmrc.student_loans.interest_rates"
G = system.parameters.gov
def dates(y):
    return [f"{y}-{m:02d}-06" for m in range(4, 13)] + [f"{y+1}-{m:02d}-06" for m in range(1, 4)]
def fr(x): return None if x == float("inf") else Fr(repr(float(x)))
def exact(plan, pay, y, rpi, L, H, add=Fr("0.03"), bank=None):
    out = 0
    for d in dates(y):
        ir = G.hmrc.student_loans.interest_rates
        s = max(rpi, Fr(0))
        if plan in ("plan_1", "plan_4"):
            out += min(s, fr(G.boe.base_rate(d)) + Fr("0.01")); continue
        r = s
        temp = d >= "2026-09-01" and d < "2027-09-01"
        if plan == "plan_2":
            r = s + (add * (pay - L) / (H - L) if L < pay <= H else add if pay > H else 0)
            if temp and pay > L: r = min(r, Fr("0.06"))
        if plan == "postgraduate":
            r = s + Fr("0.03")
            if temp: r = min(r, Fr("0.06"))
        cap = fr(ir.market_rate_cap(d))
        if cap is not None:
            ex = r - cap
            if (d >= "2023-12-01" and ex >= Fr("0.001")) or (d < "2023-12-01" and ex > 0): r = cap
        out += r
    return float(out / 12)
def people(pays, y, regions=None):
    n = len(pays)
    return {"people": {f"p{i}": {"age": {y: 30}, "employment_income": {y: float(v)}} for i, v in enumerate(pays)},
      "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(n)},
      "households": {f"h{i}": {"members": [f"p{i}"], "region": {y: (regions or ["LONDON"])[i % len(regions or [1])]}} for i in range(n)}}
PLANS = ["plan_1", "plan_2", "plan_4", "plan_5", "postgraduate"]
@pytest.mark.parametrize("y", [2021, 2022, 2023, 2024, 2025, 2026])
def test_whole_pounds_all_plans(y):
    p = system.parameters(f"{y}-04-30").gov.hmrc.student_loans
    from policyengine_uk import Simulation
    probe = Simulation(situation=people([1], y)).tax_benefit_system.parameters(y).gov.hmrc.student_loans
    L, H = Fr(repr(float(probe.thresholds.plan_2))), Fr(repr(float(probe.interest_rates.plan_2.upper_threshold)))
    print(y, L, H)
    rng = random.Random(y)
    caps = [G.hmrc.student_loans.interest_rates.market_rate_cap(d) for d in dates(y)]
    base = [c for c in caps if c != float("inf")] or [0.06]
    for k in range(5):
        rpi = Fr(repr(round(rng.choice(base) + rng.choice([0, 0.001, -0.001, -0.0005, -0.002, -0.01, -0.029, -0.03, 0.0009]), 5)))
        sit = {"people": {"a": {"age": {y: 30}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}},
               "axes": [[{"name": "employment_income", "period": y, "min": 25000, "max": 55000, "count": 30001}]]}
        sim = Simulation(situation=sit, reform={f"{P}.rpi_to_march": {str(y): float(rpi)}})
        for plan in PLANS:
            got = sim.calculate(f"{plan}_interest_rate", y)
            if plan == "plan_2": want = [exact(plan, Fr(v), y, rpi, L, H) for v in range(25000, 55001)]
            else: want = [exact(plan, None, y, rpi, L, H)] * 30001
            assert np.abs(got - np.array(want)).max() < 1e-8, (y, rpi, plan, int(np.abs(got - np.array(want)).argmax()) + 25000)
def test_pence_mixed_and_alone():
    y = 2024; L, H = Fr(27295), Fr(49130)
    rng = random.Random(1)
    for rpi in ["0.0775", "0.0771", "0.0785", "0.0695"]:
        r = Fr(rpi); pays = []
        for cap in ("0.078", "0.079", "0.08"):
            x = (Fr(cap) + Fr("0.001") - r) / Fr("0.03") * (H - L) + L
            c = int(x * 100)
            pays += [Fr(c + d, 100) for d in range(-3, 4)]
        pays += [Fr(27295), Fr("27295.01"), Fr(49130), Fr("49130.01"), Fr("49129.99"), Fr(0), Fr(100000)]
        pays += [Fr(rng.randrange(2700000, 5000000), 100) for _ in range(100)]
        ref = {f"{P}.rpi_to_march": {str(y): float(r)}}
        sim = Simulation(situation=people(pays, y, ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]), reform=ref)
        got = sim.calculate("plan_2_interest_rate", y)
        want = np.array([exact("plan_2", v, y, r, L, H) for v in pays])
        bad = np.abs(got - want) > 1e-8
        assert not bad.any(), [(float(v), g, w) for v, g, w, b in zip(pays, got, want, bad) if b]
        for i in (0, 3, 4, 7, 10, 21, 22, 30, 31):
            alone = Simulation(situation=people([pays[i]], y), reform=ref).calculate("plan_2_interest_rate", y)[0]
            assert alone == got[i]
def test_category_edges_2026_and_later_threshold():
    for y in (2026, 2031):
        p = Simulation(situation=people([1], y)).tax_benefit_system.parameters(y).gov.hmrc.student_loans
        t = p.thresholds.plan_2; print(y, repr(t), type(t), repr(p.interest_rates.plan_2.upper_threshold))
        for reform_t in (None, 30000.337, 0, 30000):
            ref = {f"{P}.rpi_to_march": {str(y): 0.07}, f"{P}.plan_2.additional_rate": {str(y): 0}, f"{P}.plan_2_and_postgraduate_cap": {str(y): 0.06}}
            v = t if reform_t is None else reform_t
            if reform_t is not None: ref["gov.hmrc.student_loans.thresholds.plan_2"] = {str(y): float(reform_t)}
            pays = [0, float(v), float(np.nextafter(np.float32(v), np.float32(np.inf))), float(v) + 0.01, 100000]
            got = Simulation(situation=people(pays, y), reform=ref).calculate("plan_2_interest_rate", y)
            print(got)
            assert got == pytest.approx([0.07 if np.float32(x) <= np.float32(v) else 0.06 for x in pays], abs=1e-8), (y, reform_t)
@pytest.mark.parametrize("y", range(2015, 2036))
def test_print_baseline(y):
    s = Simulation(situation=people([20000, 28750, 35000, 40000, 45000, 100000], y))
    print("BASE", y, *[repr(float(v)) for pl in PLANS for v in np.unique(s.calculate(f"{pl}_interest_rate", y))])
    assert True
