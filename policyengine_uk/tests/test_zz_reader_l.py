import numpy as np, pytest
from policyengine_uk import Simulation
S = "support_for_mortgage_interest_"
def run(year, u, ben="IS", other=None, region="WALES", reform=None):
    y = lambda d: {k: {year: v} for k, v in d.items()}
    P = {"o": y({"age": 75 if ben == "PC" else 50, "is_claimant_or_partner": True})}
    b = {"would_claim_uc": ben == "UC", "would_claim_pc": ben == "PC", "would_claim_housing_benefit": False, **({"income_support": 4000} if ben == "IS" else {}), **u}
    B = {"b": {"members": ["o"], **y(b)}}
    if other: P["n"] = y({"age": 30, "is_claimant_or_partner": True, **other}); B["n"] = {"members": ["n"], **y({"would_claim_uc": False})}
    sim = Simulation(situation=dict(people=P, benunits=B, households={"h": {"members": list(P), **y({"region": region, "tenure_type": "OWNED_WITH_MORTGAGE"})}}), **({"reform": reform} if reform else {}))
    return np.round(np.asarray(sim.calculate(S + "loan", year), float), 2).tolist(), np.round(np.asarray(sim.calculate(S + "non_dependant_deductions", year), float), 2).tolist(), np.asarray(sim.calculate(S + "eligible", year)).tolist()
def test_t():
    c = S + "loan_capital"; m = S + "months_on_benefit"; i = S + "insurance_payments"; o = S + "higher_limit_override"; rows = []
    for lab, a in {"negative debt": (2025, {c: -5000}), "no debt": (2025, {c: 0}), "debt 200k": (2025, {c: 200000}), "debt 200,000.01": (2025, {c: 200000.01}), "months -3": (2025, {c: 200000, m: -3}), "months 200": (2025, {c: 200000, m: 200}), "months 9": (2025, {c: 200000, m: 9}),
        "insurance -100": (2025, {c: 200000, i: -100}), "insurance 1e6": (2025, {c: 200000, i: 1e6}), "2017": (2017, {c: 200000}), "2015": (2015, {c: 200000}), "2030": (2030, {c: 200000}, "UC"), "UC earn 2022": (2022, {c: 200000}, "UC"),
        "loss-maker": (2026, {c: 200000}, "IS", {"self_employment_income": -9000, "weekly_hours": 40}), "192 exactly": (2026, {c: 200000}, "IS", {"employment_income": 9984, "weekly_hours": 16}), "192 less a pound a year": (2026, {c: 200000}, "IS", {"employment_income": 9983, "weekly_hours": 16}), "605 but 15 hours": (2026, {c: 200000}, "IS", {"employment_income": 31460, "weekly_hours": 15}), "PC override 0": (2026, {c: 200000, o: 0}, "PC"), "PC override 1": (2026, {c: 200000, o: 1}, "PC"),
        "UC reform rate 5%": (2026, {c: 200000}, "UC", None, "SCOTLAND", {"gov.dwp.support_for_mortgage_interest.standard_interest_rate": {"2026-01-01.2100-12-31": .05}})}.items(): rows.append(f"ZZ {lab}: {run(*a)}")
    pytest.fail("\n" + "\n".join(rows))
