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


@pytest.mark.parametrize("region", ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("year", [2024, 2025, 2026, 2028])
def test_sims(year, region):
    people = draw(year, 250)
    a = sim_of(people, year, region)
    relief = a("pension_contributions_relief")
    nil = np.zeros(len(people))
    b = sim_of(people, year, region, {"employee_pension_contributions": nil})
    full = lambda s: s("income_tax_pre_charges") + s("CB_HITC")
    saved = np.maximum(0, full(b) - full(a))
    law = 0.2 * relief
    cut = law.copy()
    if region in ("LONDON", "NORTHERN_IRELAND"):
        ani = b("adjusted_net_income")
        gift = b("gift_aid_grossed_up")
        inc = "non_savings_taxable_income" if year < 2027 else "earned_taxable_income"
        for whole in (True, False):
            low = {"employee_pension_contributions": nil, "net_income": b("net_income"), "adjusted_net_income": ani - (relief if whole else 0)}
            x = sim_of(people, year, region, low)
            y = sim_of(people, year, region, {**low, "gift_aid_grossed_up": gift + relief})
            step3 = np.maximum(0, x("income_tax_pre_charges") - y("income_tax_pre_charges")) * (x(inc) > 37700 + gift)
            if whole:
                law = law + step3
            else:
                cut = cut + step3
    law, cut = np.maximum(0, law - saved), np.maximum(0, cut - saved)
    pay = a(PAY)
    w = np.abs(pay - law) > 0.1
    c = np.abs(pay - cut) > 0.1
    lines = [f"{year} {region}: 250, paid {int((pay > 0).sum())}, sum {pay.sum():.2f}, not the law's amount {int(w.sum())}, further than nil {int((np.abs(pay - law) > law + 0.1).sum())}, not the amount with the allowance as without relief {int(c.sum())}"]
    for i in list(np.flatnonzero(c))[:4] + list(np.flatnonzero(w & ~c))[:3]:
        p = people[i]
        lines.append(f"w{p['employment_income']} c{p['employee_pension_contributions']} s{p['savings_interest_income']} d{p['dividend_income']} p{p['property_income']} t{p['self_employment_income']} g{p['gift_aid']} k{p['kids']}: model {pay[i]:.2f} law {law[i]:.2f} cut {cut[i]:.2f} rel {relief[i]:.0f}")
    pytest.fail("\n".join(lines), pytrace=False)
