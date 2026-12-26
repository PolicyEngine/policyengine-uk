"""Throwaway: the payment against whole simulations without the contributions."""
import numpy as np
import pytest
from policyengine_uk import Simulation

PAY = "low_earners_pension_payment"


def draw(year, n):
    rng = np.random.default_rng(year + 5)
    out = []
    for _ in range(n):
        w = int(rng.choice([rng.integers(0, 16000), rng.integers(0, 60000), rng.integers(40000, 150000)]))
        d = {"age": 45, "employment_income": w,
             "employee_pension_contributions": int(w * rng.choice([0.05, 0.3, 0.7, 0.9, 1.0])),
             "savings_interest_income": int(rng.choice([0, 0, 300, 7000, 30000])),
             "dividend_income": int(rng.choice([0, 0, 400, 9000, 50000])),
             "property_income": int(rng.choice([0, 0, 900, 9000, 30000])),
             "self_employment_income": int(rng.choice([0, 0, -5000, 4000, 30000])),
             "gift_aid": int(rng.choice([0, 0, 0, 800])),
             "pension_annual_allowance_chargeable_amount": 0,
             "kids": int(rng.choice([0, 0, 2]))}
        out.append(d)
    return out


def sim_of(people, year, region, over=None):
    ppl, bus, hh = {}, {}, {}
    for i, d in enumerate(people):
        d = dict(d)
        kids = d.pop("kids")
        for k, v in (over or {}).items():
            d[k] = float(v[i])
        ppl[f"a{i}"] = {k: {year: v} for k, v in d.items()}
        m = [f"a{i}"]
        for k in range(kids):
            ppl[f"k{i}_{k}"] = {"age": {year: 5}}
            m.append(f"k{i}_{k}")
        bus[f"b{i}"] = {"members": m}
        hh[f"h{i}"] = {"members": m, "region": {year: region}}
    s = Simulation(situation={"people": ppl, "benunits": bus, "households": hh})
    adult = np.array([x[0] == "a" for x in ppl])
    return lambda v: np.asarray(s.calculate(v, year), dtype=float)[adult]



def test_dbg():
    base = {"age": 45, "savings_interest_income": 300, "dividend_income": 0, "property_income": 0, "self_employment_income": 0,
            "gift_aid": 0, "pension_annual_allowance_chargeable_amount": 0, "kids": 0}
    p = [{**base, "employment_income": w, "employee_pension_contributions": 0} for w in (58612, 76110)]
    out = []
    for lab, over in {"plain": {}, "ani": {"adjusted_net_income": [300, 0]}, "gross gift": {"gift_aid_grossed_up": [58612, 76110]},
                      "both": {"adjusted_net_income": [300, 0], "gift_aid_grossed_up": [58612, 76110]},
                      "gift": {"gift_aid": [58612 * 0.8, 76110 * 0.8]}}.items():
        s = sim_of(p, 2025, "LONDON", over)
        out.append(lab + " " + " ".join(f"{v}={s(v).tolist()}" for v in ("income_tax_pre_charges", "non_savings_taxable_income", "earned_income_tax", "personal_allowance", "gift_aid_grossed_up", "adjusted_net_income", "net_income")))
    pytest.fail("\n".join(out), pytrace=False)
