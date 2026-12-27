"""Throwaway: the chain that nests deepest, on made-up homes."""
import sys, time
import pytest
from policyengine_uk import Simulation

Y = 2025
CUT = {"gov.contrib.cec.state_pension_increase": -0.1}
RATE = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2025-01-01.2025-12-31": 0.25}}
PEOPLE = {
    # mixed-age couple on reported income-related ESA, renting, a carer and a severely disabled partner
    "m0": dict(age=60, esa_income_reported=5000.0, pip_dl_category="ENHANCED"), "m1": dict(age=70, state_pension_reported=5000.0),
    # trader on UC who gives, with a child and an adult and a pensioner lodging
    "t0": dict(age=40, self_employment_income=12570.0, gift_aid=1000.0, personal_pension_contributions=300.0), "t1": dict(age=39, property_income=3000.0, property_rental_income=3000.0, property_finance_costs=2000.0, gift_aid=600.0), "t2": dict(age=1),
    "n0": dict(age=45, employment_income=9000.0), "q0": dict(age=72, state_pension_reported=8000.0),
    # somebody with gains and a loss
    "g0": dict(age=50, employment_income=30000.0, capital_gains_before_response=20000.0, self_employment_income=-1000.0), "g1": dict(age=49, care_hours=40.0, carers_allowance_reported=4000.0),
    "y0": dict(age=18, current_education="UPPER_SECONDARY"),
}
UNITS = {"m": (["m0", "m1"], True, False), "t": (["t0", "t1", "t2"], True, True), "n": (["n0"], False, True), "q": (["q0"], False, False), "g": (["g0", "g1", "y0"], True, True)}
HOMES = {"hm": (["m"], "WALES"), "ht": (["t", "n", "q"], "LONDON"), "hg": (["g"], "SCOTLAND")}


def build(reform):
    keys = {k: v for d in PEOPLE.values() for k, v in d.items()}
    blank = {k: ("NONE" if k == "pip_dl_category" else "NOT_IN_EDUCATION" if k == "current_education" else 0.0) for k in keys}
    return Simulation(situation=dict(
        people={n: {k: {Y: d.get(k, blank[k])} for k in keys} for n, d in PEOPLE.items()},
        benunits={u: dict(members=m, is_married={Y: w}, would_claim_uc={Y: c}) for u, (m, w, c) in UNITS.items()},
        households={h: dict(members=[p for u in us for p in UNITS[u][0]], region={Y: r}, rent={Y: 8000.0}, council_tax={Y: 1400.0}, tenure_type={Y: "RENT_FROM_COUNCIL"}) for h, (us, r) in HOMES.items()}), reform=reform)


@pytest.mark.parametrize("variable", ["gov_balance", "gov_tax", "household_net_income", "universal_credit", "tv_licence", "household_benefits"])
@pytest.mark.parametrize("reform", ["cut", "rate"])
def test_deep(reform, variable, monkeypatch):
    here, f = 0, sys._getframe()
    while f: here += 1; f = f.f_back
    peak, chain, stack = [0, 0, ""], [], []
    original = Simulation.calculate

    def spy(self, name, *a, **k):
        n, f = 0, sys._getframe()
        while f: n += 1; f = f.f_back
        stack.append(name)
        try:
            if n > peak[0]:
                peak[:] = [n, len(stack), f"{name}@{self.branch_name}"]
                chain[:] = stack
            return original(self, name, *a, **k)
        finally:
            stack.pop()

    monkeypatch.setattr(Simulation, "calculate", spy)
    sys.setrecursionlimit(3000)
    t = time.time()
    try:
        out = [round(float(x), 2) for x in build(dict(cut=CUT, rate=RATE)[reform]).calculate(variable, Y)]
    except Exception as e:
        out = f"{type(e).__name__} {str(e)[:120]}"
    finally:
        sys.setrecursionlimit(1000)
    # the spy adds one frame for each value read, as Microsimulation.calculate does
    pytest.fail(f"DEEP|{reform}|{variable}|base {here}|peak {peak[0] - here}|values {peak[1]}|{peak[2]}|{time.time() - t:.0f}s|{out}\nCHAIN|{' > '.join(c for i, c in enumerate(chain) if i % 2 == 0)[:1500]}", pytrace=False)
