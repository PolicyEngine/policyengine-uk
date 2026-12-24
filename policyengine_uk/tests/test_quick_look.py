import hashlib
import numpy as np
import pytest
from policyengine_uk import Simulation

PLACES = [
    dict(country="ENGLAND", region="LONDON"),
    dict(country="ENGLAND", region="NORTH_EAST"),
    dict(country="ENGLAND", region="SOUTH_EAST", local_authority="OXFORD"),
    dict(country="ENGLAND", region="LONDON", local_authority="MERTON"),
    dict(country="ENGLAND", region="LONDON", local_authority="NEWHAM"),
    dict(country="ENGLAND", region="LONDON", local_authority="WESTMINSTER"),
    dict(country="ENGLAND", region="LONDON", local_authority="KINGSTON_UPON_THAMES"),
    dict(country="SCOTLAND", region="SCOTLAND"),
    dict(country="WALES", region="WALES"),
    dict(country="NORTHERN_IRELAND", region="NORTHERN_IRELAND"),
    dict(country="ENGLAND", region="SOUTH_EAST", local_authority="OXFORD"),
]
NAMES = """uc_maximum_amount uc_unearned_income uc_income_reduction universal_credit_pre_benefit_cap uc_benefit_cap_reduction
uc_benefit_cap_reduction_after_floor uc_deductions uc_has_deduction universal_credit is_uc_entitled benefit_cap_reduction
council_tax_reduction_universal_credit_award council_tax_reduction_tax_deduction council_tax_reduction_applicable_income
council_tax_reduction_working_age_applicable_income council_tax_reduction_working_age_unearned_income
council_tax_reduction_relevant_universal_credit_payments council_tax_reduction_pensioner oxford_council_tax_reduction
simulated_council_tax_reduction_benunit housing_benefit forgoes_universal_credit_for_tax_free_childcare tax_free_childcare
household_net_income""".split()


@pytest.mark.parametrize("floor", [0, 0.85])
@pytest.mark.parametrize("year", [2021, 2023, 2024, 2025, 2026])
def test_digest(year, floor):
    rng = np.random.default_rng(year)
    P, B, HH = {}, {}, {}
    for n in range(330):
        kids = int(rng.integers(0, 4))
        housing = float(rng.choice([0, 1000.19, 4000, 9000.19, 21000]))
        m = []
        for a in range(int(rng.integers(1, 4))):
            m.append(f"a{n}_{a}")
            P[m[-1]] = {
                "age": int(rng.choice([19, 25, 35, 50, 60, 70])),
                "employment_income": float(rng.choice([0, 0, 6000, 14000.55, 19500, 27000, 32000])),
                "self_employment_income": float(rng.choice([0, 0, 0, 5000])),
                "state_pension": float(rng.choice([0, 0, 5000])),
                "spousal_maintenance_income": float(rng.choice([0, 0, 2400.55])),
            }
            if rng.random() < 0.3:
                P[m[-1]]["employment_income_tax_paid"] = 200.0
        if n % 5 == 0 and year == 2026:
            P[m[0]]["spousal_maintenance_income"] = round((424.90 + 303.94 * kids) * 12 + housing, 2)
        for k in range(kids):
            m.append(f"c{n}_{k}")
            P[m[-1]] = {"age": int(rng.integers(0, 17)), "childcare_expenses": float(rng.choice([0, 0, 3000]))}
        B[f"b{n}"] = {"members": m, "would_claim_uc": bool(rng.random() < 0.9), "claims_all_entitled_benefits": True, "uc_housing_costs_element": housing}
        if n % 2:
            B[f"b{n}"]["uc_deduction_rate"] = float(rng.choice([0, 0.1, 0.25]))
        HH[f"h{n}"] = {"members": m, "council_tax": 1800, "savings": float(rng.choice([0, 0, 7000])), **PLACES[n % len(PLACES)]}
    reform = {"gov.dwp.universal_credit.deductions.protected_floor": floor} if floor else None
    s = {k: {i: {a: (b if a == "members" else {year: b}) for a, b in v.items()} for i, v in g.items()} for k, g in (("people", P), ("benunits", B), ("households", HH))}
    sim = Simulation(situation=s, reform=reform)
    out = []
    allh = hashlib.sha1()
    for v in NAMES:
        x = np.asarray(sim.calculate(v, year))
        h = hashlib.sha1(x.tobytes()).hexdigest()
        allh.update(h.encode())
        out.append(f"{h[:6]}:{int((x != 0).sum())}")
    assert 0, f"DIGEST {year} {floor} {allh.hexdigest()[:12]} " + " ".join(out)
