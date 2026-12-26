"""Throwaway look: made-up homes, main's code against the repair's."""
import json
import sys

import numpy as np

BASE, HB = 12_000, "RENT_FROM_COUNCIL"


def fixed():
    A = {"care_hours": 40, "age": 45}
    P = {"care_hours": 40, "age": 70, "state_pension": 0}
    out = []
    def add(name, people, bu=None, hh=None, country="SCOTLAND"):
        out.append((name, [(people, {"would_claim_uc": False, **(bu or {})})],
                    {"country": country, "tenure_type": HB, "rent": 9_000, "council_tax": 1_500, **(hh or {})}))
    add("overlimit w12k p9k", [{**A, "employment_income": 12_000, "private_pension_income": 9_000}])
    add("overlimit w14k p5k", [{**A, "employment_income": 14_000, "private_pension_income": 5_000}])
    add("overlimit se12k p9k", [{**A, "self_employment_income": 12_000, "private_pension_income": 9_000}])
    add("overlimit pensioner w12k p9k", [{**P, "employment_income": 12_000, "private_pension_income": 9_000}], hh={"rent": 14_000})
    add("overlimit pensioner couple", [{**P, "employment_income": 12_000, "private_pension_income": 9_000}, {"age": 71, "state_pension": 5_000}], hh={"rent": 14_000})
    add("overlimit pens se couple", [{**P, "self_employment_income": 12_000, "private_pension_income": 9_000}, {"age": 71, "state_pension": 5_000}], hh={"rent": 14_000})
    add("overlimit div", [{**P, "employment_income": 12_000, "private_pension_income": 9_000, "dividend_income": 1_500}], hh={"rent": 14_000})
    add("overlimit uc", [{**A, "employment_income": 12_000, "private_pension_income": 9_000}], bu={"would_claim_uc": True})
    add("overlimit WTC", [{**A, "employment_income": 12_000, "private_pension_income": 9_000, "weekly_hours": 30, "working_tax_credit_reported": 1}])
    add("overlimit PC", [{**P, "employment_income": 9_000, "private_pension_income": 9_000}, {"age": 71, "state_pension": 1_000, "care_hours": 40}])
    add("overlimit eng", [{**A, "employment_income": 12_000, "private_pension_income": 9_000}], country="ENGLAND")
    add("carer w7k p9k", [{**A, "employment_income": 7_000, "private_pension_income": 9_000}])
    add("carer w7k", [{**A, "employment_income": 7_800}])
    add("pens carer p15k", [{**P, "private_pension_income": 15_000}])
    add("pens carer w7k p9k", [{**P, "employment_income": 7_000, "private_pension_income": 9_000}])
    add("partner earns", [{**A, "private_pension_income": 9_500}, {"age": 45, "employment_income": 12_000}])
    add("spouse carer overlimit", [{"age": 45, "private_pension_income": 13_000}, {**A, "employment_income": 12_000}])
    for c in ("ENGLAND", "SCOTLAND"):
        for y, i in (("self_employment_income", 6_000), ("employment_income", 6_000), ("employment_income", 0)):
            for age in (70, 45):
                add(f"ex {c[0]} {y[:4]} int{i} age{age}", [{**P, "age": age, y: 12_000, "private_pension_income": 9_000, "savings_interest_income": i}], hh={"rent": 14_000}, country=c)
        add(f"ex {c[0]} couple", [{**P, "employment_income": 12_000, "private_pension_income": 3_000, "savings_interest_income": 3_000}, {"age": 67, "care_hours": 40, "state_pension": 0, "private_pension_income": 11_000}], hh={"rent": 16_000}, country=c)
    return out


def drawn(n, seed):
    r = np.random.default_rng(seed)
    pick = lambda *x: x[r.integers(len(x))]
    out = []
    def adult(age):
        p = {"age": int(age), "care_hours": int(pick(0, 34, 35, 40, 40, 40))}
        if r.random() < .45:
            p["employment_income"] = float(pick(3_000, 5_000, 6_000, 7_000, 7_852, 7_853, 10_192, 10_193, 11_000, 12_570, 15_000, 22_000, 35_000, 55_000, 101_000))
            if r.random() < .4:
                p["employment_income_tax_paid"] = float(pick(0, 1, 300, 1_200, 2_500, 9_000))
        if r.random() < .12:
            p["self_employment_income"] = float(pick(-2_000, 1_000, 5_000, 9_000, 16_000, 30_000))
        if r.random() < .5:
            p["private_pension_income"] = float(pick(100, 4_000, 7_651.4, 8_000, 9_000, 10_500, 12_570, 15_000, 23_000, 48_000, 98_000))
        if age >= 66:
            p["state_pension"] = float(pick(0, 0, 1_000, 3_500, 7_000, 9_600))
        else:
            p["state_pension"] = 0.0
        if r.random() < .2:
            p["savings_interest_income"] = float(pick(200, 900, 1_500, 6_000))
        if r.random() < .15:
            p["dividend_income"] = float(pick(400, 2_000, 9_000))
        if r.random() < .15:
            p["property_income"] = float(pick(800, 4_000, 12_000))
        if r.random() < .1:
            p["statutory_sick_pay"] = 1_000.0
        if r.random() < .1:
            p["benefits_in_kind"] = 1_200.0
        if r.random() < .15:
            p["pension_contributions"] = float(pick(500, 2_000))
        if r.random() < .15:
            p["esa_income_reported"] = 1.0
        if r.random() < .15:
            p["student_loan_plan"] = pick("PLAN_1", "PLAN_2", "PLAN_4")
        if r.random() < .15:
            p["is_disabled_for_benefits"] = True
        if r.random() < .25:
            p["weekly_hours"] = float(pick(16, 30, 37))
        if r.random() < .3:
            p["working_tax_credit_reported"] = 1.0
            p["child_tax_credit_reported"] = 1.0
        return p
    for i in range(n):
        families = []
        for f in range(int(pick(1, 1, 1, 2, 2, 3))):
            people = [adult(pick(17, 25, 40, 40, 55, 64, 66, 67, 70, 81))]
            if r.random() < .5:
                people.append(adult(max(18, people[0]["age"] + int(r.integers(-8, 8)))))
            for _ in range(int(pick(0, 0, 0, 1, 2, 3))):
                people.append({"age": int(r.integers(0, 16))})
            families.append((people, {"would_claim_uc": bool(r.random() < .35)}))
        hh = {"country": pick("SCOTLAND", "SCOTLAND", "SCOTLAND", "SCOTLAND", "ENGLAND", "WALES", "NORTHERN_IRELAND"),
              "tenure_type": pick(HB, HB, "RENT_PRIVATELY", "OWNED_OUTRIGHT"),
              "rent": float(pick(4_000, 7_000, 12_000)), "council_tax": float(pick(0, 1_200, 2_400)),
              "savings": float(pick(0, 0, 5_000, 12_000, 17_000))}
        if hh["tenure_type"] == "OWNED_OUTRIGHT":
            hh["rent"] = 0.0
        out.append((f"d{i}", families, hh))
    return out


def over(n, seed):
    """Carers whose pay is at or over the Carer's Allowance limit."""
    r = np.random.default_rng(seed)
    pick = lambda *x: x[r.integers(len(x))]
    out = []
    for i in range(n):
        def carer():
            p = {"age": int(pick(45, 62, 67, 70, 80)), "care_hours": 40, "state_pension": 0.0}
            p[pick("employment_income", "self_employment_income")] = float(pick(9_000, 11_000, 12_000, 14_000, 20_000, 33_000))
            p["private_pension_income"] = float(pick(0, 3_000, 6_000, 9_000, 12_000, 18_000, 36_000))
            if r.random() < .5:
                p["savings_interest_income"] = float(pick(900, 3_000, 6_000))
            if r.random() < .25:
                p["dividend_income"] = float(pick(1_500, 6_000))
            return p
        people = [carer()]
        if r.random() < .5:
            q = carer() if r.random() < .3 else {"age": int(pick(45, 67, 71)), "state_pension": 0.0, "private_pension_income": float(pick(0, 5_000, 11_000)), "care_hours": int(pick(0, 40))}
            people.append(q)
        out.append((f"o{i}", [(people, {"would_claim_uc": False})], {"country": pick("SCOTLAND", "SCOTLAND", "ENGLAND"), "tenure_type": "RENT_FROM_COUNCIL", "rent": float(pick(9_000, 16_000)), "council_tax": float(pick(1_500, 2_600)), "savings": 0.0}))
    return out


def situation(year, homes, extra=None):
    at = lambda d: {k: {year: v} for k, v in d.items()}
    P, B, H = {}, {}, {}
    for i, (name, families, hh) in enumerate(homes):
        ids = []
        for j, (people, bu) in enumerate(families):
            mine = [f"p{i}_{j}_{k}" for k in range(len(people))]
            for pid, p in zip(mine, people):
                P[pid] = at(p)
            B[f"b{i}_{j}"] = {"members": mine, **at(bu)}
            ids += mine
        H[f"h{i}"] = {"members": ids, **at(hh)}
    return {"people": P, "benunits": B, "households": H}


VARS = """carers_allowance carer_support_payment scottish_carer_supplement carers_allowance_supplement social_security_income
income_tax income_support_applicable_income income_support jsa_income esa_income_mixed_age_limit esa_income pension_credit_income
pension_credit housing_benefit_applicable_income housing_benefit tax_credits_current_year_income tax_credits uc_unearned_income
uc_earned_income universal_credit council_tax_reduction_applicable_income council_tax_reduction_assessable_capital council_tax_benefit
student_loan_repayment winter_fuel_allowance child_benefit household_benefits household_tax household_net_income hbai_household_net_income
pre_budget_change_household_net_income gov_spending""".split()


def run(year, homes, out, zero=False, add=None):
    import policyengine_uk
    from policyengine_uk import Simulation
    import copy
    homes = copy.deepcopy(homes)
    flat = [p for h in homes for f in h[1] for p in f[0]]
    if zero:
        for p in flat:
            p["carers_allowance_supplement"] = 0.0
            p["scottish_carer_supplement"] = 0.0
    if add is not None:
        for p, x in zip(flat, add):
            p["private_pension_income"] = p.get("private_pension_income", 0.0) + float(x)
    sim = Simulation(situation=situation(year, homes))
    res = {}
    for v in VARS:
        if v not in sim.tax_benefit_system.variables:
            res[v] = None
            continue
        res[v] = np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)
        if v in ("income_tax", "carers_allowance_supplement", "scottish_carer_supplement"):
            res["p_" + v] = np.asarray(sim.calculate(v, year), dtype=float)
    np.savez(out, where=policyengine_uk.__file__, **{k: v for k, v in res.items() if v is not None})


if __name__ == "__main__":
    year, n, mode, out, extra = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
    homes = fixed() + over(120, 5 + year) + drawn(n, 3605 + year)
    run(year, homes, out, zero=mode == "zero", add=np.load(extra)["p_carers_allowance_supplement"] if mode == "add" else None)
