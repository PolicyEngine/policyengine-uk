import numpy as np, pytest
from policyengine_uk import Simulation
A = "esa_contrib_assessed_"
def home(year, pay, rent, region, x, adults=1, ten="RENT_FROM_COUNCIL"):
    y = lambda d: {k: {year: v} for k, v in d.items()}
    P = {"a": y({"age": 45, "is_parent": True, "is_claimant_or_partner": True, "employment_income": pay, "weekly_hours": 30 if pay else 0})}
    if adults == 2: P["b"] = y({"age": 45, "is_parent": True, "is_claimant_or_partner": True})
    P["s"] = y({"age": 18, "is_claimant_or_partner": False, "current_education": "POST_SECONDARY", **x})
    s = Simulation(situation=dict(people=P, benunits={"b": {"members": list(P), **y({"would_claim_uc": True})}}, households={"h": {"members": list(P), **y({"region": region, "rent": rent, "tenure_type": ten, "council_tax": 0})}}))
    g = lambda v: float(np.asarray(s.calculate(v, year), float).sum())
    return g("household_net_income") - g("esa_contrib"), g("universal_credit"), g("uc_work_allowance"), g("benefit_cap_reduction"), g("uc_maximum_amount") if "uc_maximum_amount" in s.tax_benefit_system.variables else 0
f = lambda w: {"esa_contrib_use_assessed_award": True, A + "conditions_met": True, A + "work_related_group_weeks": w}
def test_t():
    rows = []
    for year, pay, rent, region, ad in ((2025, 15000, 9000, "NORTH_EAST", 1), (2025, 15000, 9000, "NORTH_EAST", 2), (2025, 0, 9000, "NORTH_EAST", 1), (2025, 0, 24000, "LONDON", 1), (2026, 15000, 9000, "WALES", 1), (2019, 15000, 9000, "SCOTLAND", 1)):
        no, full, rep = (home(year, pay, rent, region, x, ad) for x in ({}, f(52), {"esa_contrib_reported": 1000}))
        rows.append(f"ZZ {year} pay {pay} rent {rent} {region} adults {ad}: net less ESA: no award {no[0]:.0f} (wa {no[2]:.0f} cap {no[3]:.0f}) full {full[0]:.0f} (wa {full[2]:.0f} cap {full[3]:.0f}) reported {rep[0]:.0f}")
        for w in (1, 13, 26, 39, 51):
            h = home(year, pay, rent, region, f(w), ad); mix = no[0] + (full[0] - no[0]) * w / 52
            rows.append(f"ZZ   {w} weeks: weekly count {mix:.0f} switch {h[0]:.0f} (off by {h[0] - mix:+.0f}) reported off by {rep[0] - mix:+.0f} | wa {h[2]:.0f} cap {h[3]:.0f}")
    pytest.fail("\n" + "\n".join(rows))
