import numpy as np, pytest
from policyengine_uk import Simulation
A = "esa_contrib_assessed_"
OUT = "esa_contrib universal_credit uc_unearned_income uc_LCWRA_element uc_LCW_element uc_child_element uc_work_allowance benefit_cap_reduction child_benefit child_tax_credit housing_benefit council_tax_benefit household_net_income".split()
def fam(year, x, rent=24000, adult={}, kids=2, uc=True, region="LONDON"):
    y = lambda d: {k: {year: v} for k, v in d.items()}
    P = {"a": y({"age": 45, "is_parent": True, "is_claimant_or_partner": True, **adult}), "s": y({"age": 18, "is_claimant_or_partner": False, "current_education": "POST_SECONDARY", **x})}
    for k in range(kids): P[f"k{k}"] = y({"age": 9 + k, "is_claimant_or_partner": False})
    return Simulation(situation=dict(people=P, benunits={"b": {"members": list(P), **y({"would_claim_uc": uc})}}, households={"h": {"members": list(P), **y({"region": region, "rent": rent, "tenure_type": "RENT_FROM_COUNCIL", "council_tax": 1500})}}))
def f(s=0, w=0, a=0): return {"esa_contrib_use_assessed_award": True, A + "conditions_met": True, A + "support_group_weeks": s, A + "work_related_group_weeks": w, A + "assessment_phase_weeks": a}
def test_t():
    rows = []
    for year, kw in ((2025, {}), (2025, dict(rent=9000, adult={"employment_income": 9000})), (2019, dict(uc=False)), (2016, {})):
        rows.append(f"ZZ {year} {kw}")
        for lab, x in (("none", {}), ("reported 3000", {"esa_contrib_reported": 3000}), ("support 30", f(30)), ("support 51", f(51)), ("support 52", f(52)), ("wrag 30", f(0, 30)), ("wrag 52", f(0, 52))):
            sim = fam(year, x, **kw); rows.append(f"ZZ  {lab}: " + " ".join(f"{v[:14]}={np.asarray(sim.calculate(v, year), float).sum():.0f}" for v in OUT)[:370])
    pytest.fail("\n" + "\n".join(rows))
