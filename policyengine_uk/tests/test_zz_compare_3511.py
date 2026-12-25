"""Throwaway comparison on made-up homes: student inputs left out, then entered."""
import hashlib
import numpy as np
import pytest
from policyengine_uk import Simulation

HOMES = 66
L, G, N = "student_loan_counted_for_benefits", "student_grant_counted_for_benefits", "uc_student_income_assessment_periods"
PLACES = [("SCOTLAND", "SCOTLAND", None), ("WALES", "WALES", None), ("ENGLAND", "NORTH_WEST", None), ("NORTHERN_IRELAND", "NORTHERN_IRELAND", None),
          ("ENGLAND", "LONDON", "MERTON"), ("ENGLAND", "LONDON", "NEWHAM"), ("ENGLAND", "LONDON", "KINGSTON_UPON_THAMES"), ("ENGLAND", "LONDON", "WESTMINSTER"),
          ("ENGLAND", "SOUTH_EAST", "OXFORD"), ("SCOTLAND", "SCOTLAND", None), ("WALES", "WALES", None)]
R = ["household_net_income", "universal_credit", "council_tax_reduction", "scottish_child_payment", "housing_benefit", "tax_free_childcare"]
MORE = ["household_benefits", "household_tax", "uc_deductions", "uc_benefit_cap_reduction_after_floor", "pension_credit", "child_benefit", "council_tax_reduction_pensioner",
        "council_tax_reduction_non_dep_deductions", "council_tax_reduction_working_age_applicable_income", "council_tax_reduction_applicable_income",
        "council_tax_reduction_working_age_applicable_amount", "oxford_council_tax_reduction", "simulated_council_tax_reduction_benunit", "free_school_meals",
        "council_tax_reduction_universal_credit_award", "council_tax_reduction_working_age_unearned_income", "household_benefits_individual_non_dep_deduction"]


def draw(year):
    r = np.random.default_rng(90_210 + 7 * year)
    pick = lambda *a: a[int(r.integers(0, len(a)))]
    homes = []
    for h in range(HOMES):
        units = []
        for u in range(1 + (r.random() < .35)):
            top = int(r.integers(21, 74))
            grown = []
            for _ in range(1 + (r.random() < .45)):
                a = {"age": max(18, top - int(r.integers(0, 8))), "employment_income": round(float(r.choice([0, 0, 1, 1, 1]) * r.gamma(2, 7_500)), 2),
                     "self_employment_income": round(float(r.choice([0, 0, 0, 0, 0, 1]) * r.gamma(2, 4_000)), 2), "weekly_hours": float(r.integers(0, 41)), "would_claim_scp": True,
                     "private_pension_income": round(float((r.random() < .1) * r.gamma(2, 1_500)), 2), "savings_interest_income": round(float((r.random() < .15) * r.gamma(1, 300)), 2),
                     "spousal_maintenance_income": round(float((r.random() < .08) * r.gamma(2, 900)), 2), "is_disabled_for_benefits": bool(r.random() < .12),
                     "pip_dl_category": pick("NONE", "NONE", "NONE", "NONE", "NONE", "STANDARD")}
                if a["age"] > 66:
                    a["state_pension"] = round(float(r.uniform(3_000, 11_500)), 2)
                if r.random() < .5:
                    s = {N: int(r.choice([9, 9, 9, 10, 12, int(r.integers(1, 13))]))}
                    if r.random() < .65:
                        s[L] = round(float(r.uniform(1_000, 16_000)), 2)
                    if L not in s or r.random() < .2:
                        s[G] = round(float(r.gamma(2, 2_500)), 2)
                    if r.random() < .5:
                        s["student_loans"] = s.get(L, 0.0)
                    a["S"] = s
                grown.append(a)
            kids = [{"age": int(r.integers(0, 17)), "childcare_expenses": round(float((r.random() < .3) * r.gamma(2, 1_800)), 2)} for _ in range(int(r.choice([0, 0, 1, 1, 2, 3, 4])))]
            units.append((grown, kids, {"would_claim_uc": bool(r.random() < .85), "claims_all_entitled_benefits": bool(r.random() < .9), "is_married": len(grown) == 2,
                          "uc_housing_costs_element": round(float((r.random() < .6) * r.uniform(2_500, 17_000)), 2), "uc_deduction_rate": float(pick(0, 0, 0, .05, .15))}))
        homes.append((units, PLACES[h % len(PLACES)], float(pick(0, 0, 0, 0, 6_800, 15_000)), round(float(r.uniform(900, 3_200)), 2)))
    return homes


def build(homes, year, student):
    P, B, H = {}, {}, {}
    y = lambda d: {k: {year: v} for k, v in d.items() if k != "S"}
    for h, (units, (c, reg, la), sav, ct) in enumerate(homes):
        everyone = []
        for u, (grown, kids, bu) in enumerate(units):
            mem = []
            for i, a in enumerate(grown + kids):
                k = f"p{h}_{u}_{i}"
                s = a.get("S", {})
                P[k] = {**y(a), **y(s if student else {k: v for k, v in s.items() if k == "student_loans"})}
                mem.append(k)
            B[f"b{h}_{u}"] = {"members": mem, **y(bu)}
            everyone += mem
        H[f"h{h}"] = {"members": everyone, **y({"country": c, "region": reg, "savings": sav, "council_tax": ct}), **(y({"local_authority": la}) if la else {})}
    return Simulation(situation={"people": P, "benunits": B, "households": H})


def values(sim, year):
    out = {n: np.array(sim.calculate(n, year)).astype("float32") for n in R + MORE}
    home = {n: np.array(sim.calculate(n, year, map_to="household")).astype(float) for n in R}
    return out, home


@pytest.mark.parametrize("year", range(2015, 2031))
def test_compare(year):
    homes = draw(year)
    sim = build(homes, year, False)
    raw, plain = values(sim, year)
    out = [f"{year} DIGEST " + " ".join(hashlib.md5(v.tobytes()).hexdigest()[:5] for v in raw.values())]
    if L not in sim.tax_benefit_system.variables:
        pytest.fail(out[0])
    raw2, new = values(build(homes, year, True), year)
    stud = np.array([any("S" in a for g, _, _ in units for a in g) for units, *_ in homes])
    leak = sum(float(np.abs(new[n] - plain[n])[~stud].max(initial=0)) for n in R)
    out.append(f"{year} homes={len(homes)} students={stud.sum()} leak={leak:.4f}")
    heads, u = [], 0
    for units, *_ in homes:
        heads.append(u)
        u += len(units)
    kinds = []
    for j, (units, *_) in enumerate(homes):
        b = heads[j]
        own, other = any("S" in a for a in units[0][0]), any("S" in a for g, _, _ in units[1:] for a in g)
        before, after = raw["universal_credit"][b], raw2["universal_credit"][b]
        kinds.append("other" if not own else "never" if before == 0 else "ended" if after == 0 else "kept")
    for n in R:
        d = new[n] - plain[n]
        by = {}
        for j in np.where(np.abs(d) > .1)[0]:
            k = homes[j][1][0][:2] + (homes[j][1][2] or "")[:3] + ("." + kinds[j] if n == "council_tax_reduction" else "")
            by.setdefault(k, []).append((round(d[j], 1), j))
        if by:
            out.append(f"{year} {n[:9]} " + " ".join(f"{k}:{sum(x > 0 for x, _ in v)}/{sum(x < 0 for x, _ in v)}[{min(v)[0]:.0f}h{min(v)[1]},{max(v)[0]:.0f}h{max(v)[1]}]" for k, v in sorted(by.items())))
    pytest.fail("\n".join(out))


@pytest.mark.parametrize("year, h", [(2027, 48), (2022, 37), (2015, 16), (2020, 55), (2019, 33)])
def test_detail(year, h):
    homes = draw(year)
    b = sum(len(x[0]) for x in homes[:h])
    names = ["universal_credit", "uc_maximum_amount", "uc_earned_income_before_work_allowance", "uc_unearned_income", "uc_student_income_reduction", "council_tax_reduction_applicable_amount", "council_tax_reduction_applicable_income",
             "council_tax_reduction_working_age_applicable_amount", "council_tax_reduction_working_age_applicable_income", "council_tax_reduction_working_age_childcare_deduction", "council_tax_reduction_tax_deduction", "council_tax_reduction_non_dep_deductions", "council_tax_reduction_pensioner", "simulated_council_tax_reduction_benunit"]
    out = [f"DETAIL {year} h{h} {homes[h][1]} {homes[h][2:]}"] + [str(u)[:390] for u in homes[h][0]] + [str(u)[390:780] for u in homes[h][0]]
    for s in (False, True):
        sim = build(homes, year, s)
        out.append(f"student={s} " + " ".join(f"{n.replace('council_tax_reduction', 'ctr').replace('applicable', 'app')}={float(sim.calculate(n, year)[b]):.2f}" for n in names if s or "zz" not in n)[:390])
        if s:
            v = sim.calculate("council_tax_reduction_working_age_student_income", year)
            out.append("si " + str(np.round(np.array(sim.calculate("council_tax_reduction_working_age_student_income", year, map_to="benunit"))[b], 2)))
    pytest.fail("\n".join(out))
