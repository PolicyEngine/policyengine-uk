import numpy as np
import pytest
from policyengine_uk import Simulation

F = "is_before_first_september_following_16th_birthday"
L = "is_looked_after_by_local_authority"
DED = "council_tax_reduction_working_age_childcare_deduction"
Y = 2025
T = []


def sit(families, y=Y, homes=None):
    """families: list of (people facts, benunit facts, household facts)"""
    P, B, H = {}, {}, {}
    for i, (ps, b, h) in enumerate(families):
        m = [f"p{i}_{j}" for j in range(len(ps))]
        for n, f in zip(m, ps):
            P[n] = {k: {y: v} for k, v in f.items()}
        B[f"b{i}"] = {"members": m, **{k: {y: v} for k, v in {"would_claim_uc": True, **b}.items()}}
        H[f"h{i}"] = {"members": m, **{k: {y: v} for k, v in {"region": "LONDON", **h}.items()}}
    return {"people": P, "benunits": B, "households": H}


def g(s, v, y=Y, i=0):
    return round(float(np.asarray(s.calculate(v, y))[i]), 5)


def safe(label, fn):
    try:
        T.append(f"{label}: {fn()}")
    except Exception as e:
        T.append(f"{label}: ERR {type(e).__name__} {str(e)[:150]}")


OLD = {"age": 17, "date_of_birth": 20080901}


def home(kind, pay=14_000, **parent):
    pa = {"age": 35, "employment_income": pay, **parent}
    if kind == "other":
        return [([pa, {**OLD, "childcare_expenses": 6000}, {"age": 6}], {}, {}), ([{"age": 40}, {"age": 16, F: True}], {}, {})]
    if kind == "sibling":
        return [([pa, {**OLD, "childcare_expenses": 3000}, {"age": 16, F: True}], {}, {})]
    return [([pa, {**OLD, "childcare_expenses": 6000}, {"age": 6}], {}, {}), ([{"age": 40}, {"age": 16}], {}, {})]


def copies(kind):
    s = Simulation(situation=sit(home(kind)))
    v = "universal_credit"
    r = {"clone": g(s.clone(), v), "branch": g(s.get_branch("c"), v), "clone_of_branch": g(s.get_branch("d").clone(), v),
         "branch_of_branch": g(s.get_branch("e").get_branch("f"), v), "sim": g(s, v),
         "clone_after": g(s.clone(), v), "mtr": g(s, "marginal_tax_rate"), "cliff": g(s, "cliff_gap"),
         "mtr_in_clone": g(s.clone(), "marginal_tax_rate")}
    return r


def reform_copy(kind):
    ref = {"gov.dwp.universal_credit.means_test.reduction_rate": {"2025-01-01.2100-12-31": 0.5}}
    s = Simulation(situation=sit(home(kind)), reform=ref)
    return {"uc": g(s, "universal_credit"), "mtr": g(s, "marginal_tax_rate"), "base_uc": g(s.baseline, "universal_credit")}


def axes():
    x = sit(home("other"))
    x["axes"] = [[{"name": "employment_income", "count": 4, "min": 8000, "max": 20000, "period": Y, "index": 0}]]
    s = Simulation(situation=x)
    n = len(np.asarray(s.calculate("marginal_tax_rate", Y))) // 4
    return (np.round(np.asarray(s.calculate("universal_credit", Y))[::2], 2).tolist(), np.round(np.asarray(s.calculate("marginal_tax_rate", Y))[::n], 3).tolist())


def full_array(vals):
    s = Simulation(situation=sit(home("other")))
    s.set_input(F, Y, vals)
    return {"uc": g(s, "universal_credit"), "element": g(s, "uc_childcare_element"), "clone": g(s.clone(), "uc_childcare_element"), "mtr": g(s, "marginal_tax_rate")}


def deductions(kind, pay):
    ref = {"gov.dwp.universal_credit.means_test.reduction_rate": {"2025-01-01.2100-12-31": 0.5}}
    fam = home(kind, pay)
    d = {"uc_deduction_random_draw": 0.2, "uc_latent_deduction_rate": 0.15, "uc_deduction_combination": "ADVANCE_ONLY"}
    fam[0] = (fam[0][0], d, fam[0][2])
    fam[1] = ([{**fam[1][0][0], "employment_income": 150_000}, fam[1][0][1]], d, {})
    b = Simulation(situation=sit(fam)); s = Simulation(situation=sit(fam), reform=ref)
    return {"base_award": g(b, "universal_credit_pre_benefit_cap"), "ref_award": g(s, "universal_credit_pre_benefit_cap"), "carries": bool(g(s, "uc_award_carries_deductions")), "ref_ded": g(s, "uc_deductions"), "base_ded": g(b, "uc_deductions"), "ref_uc": g(s, "universal_credit"), "ref_net": g(s, "household_net_income")}


def disabled(region, y, facts, dob=None, age=16):
    k = {"age": age, "date_of_birth": dob or (y - 16) * 10000 + 801, "childcare_expenses": 5000, **facts}
    s = Simulation(situation=sit([([{"age": 35, "employment_income": 60_000 if y > 2019 else 50_000, "weekly_hours": 35}, {"age": 6, "childcare_expenses": 2000}, k], {}, {"region": region, "council_tax": 2000})], y))
    return (g(s, "universal_credit", y), g(s, DED, y), g(s, "council_tax_reduction", y), "dla_m", g(s, "dla_m", y, 2), "cdp", g(s, "child_disability_payment", y, 2))


def ctr_paid(region, y, facts, pay):
    k = {"age": 16, "date_of_birth": (y - 16) * 10000 + 801, "childcare_expenses": 5000, **facts}
    s = Simulation(situation=sit([([{"age": 35, "employment_income": pay, "weekly_hours": 35}, {"age": 6, "childcare_expenses": 2000}, k], {"would_claim_uc": False}, {"region": region, "council_tax": 2000})], y))
    return (pay, g(s, DED, y), g(s, "council_tax_reduction", y), g(s, "household_net_income", y))


def gap(flags):
    a, b = {"age": 55, "employment_income": 12000}, {"age": 30, "childcare_expenses": 6000}
    if flags:
        a[flags] = b[flags] = True
    s = Simulation(situation=sit([([a, b, {"age": 6}], {}, {})]))
    return (g(s, "uc_childcare_element"), g(s, "universal_credit"))


def simple(ps, region="LONDON", vs=("uc_childcare_element", "universal_credit"), y=Y, **h):
    s = Simulation(situation=sit([(ps, {}, {"region": region, **h})], y))
    return tuple(g(s, v, y) for v in vs)


def test_table():
    for k in ("other", "sibling", "none"):
        safe(f"copies {k}", lambda: copies(k))
        safe(f"reform {k}", lambda: reform_copy(k))
    safe("axes other", axes)
    safe("full array same as stored", lambda: full_array([False, False, False, False, True]))
    safe("full array all false", lambda: full_array([False] * 5))
    safe("full array all true", lambda: full_array([True] * 5))
    for k in ("none", "other"):
        for pay in (30_000, 42_000, 45_000):
            safe(f"deductions {k} {pay}", lambda: deductions(k, pay))
    for region in ("SCOTLAND", "WALES"):
        for y in (2016, 2019, 2025):
            for lab, f in (("none", {}), ("pip_m", {"pip_m": 1500}), ("pip_m STANDARD", {"pip_m_category": "STANDARD"}), ("pip_dl", {"pip_dl": 3000}), ("dla_m", {"dla_m": 1500}), ("dla_m LOWER", {"dla_m_category": "LOWER"}), ("dla_sc LOWER", {"dla_sc_category": "LOWER"}), ("cdp_m LOWER", {"cdp_mobility_category": "LOWER"}), ("flag", {"is_disabled_for_benefits": True})):
                if region == "WALES" and lab in ("cdp_m LOWER", "flag") or (y == 2016 and lab not in ("none", "dla_m LOWER", "pip_m")):
                    continue
                safe(f"disabled {region} {y} {lab}", lambda: disabled(region, y, f))
    for y, f in ((2016, {}), (2016, {"dla_m_category": "LOWER"}), (2019, {"dla_m_category": "LOWER"}), (2019, {"pip_m_category": "STANDARD"})):
        for pay in (16_000, 20_000, 24_000):
            safe(f"CTR paid, no UC claim, SCOTLAND {y} {f}", lambda: ctr_paid("SCOTLAND", y, f, pay))
    for fl in (None, "is_claimant_or_partner", "is_parent"):
        safe(f"couple 55/30 costs on 30, {fl}", lambda: gap(fl))
    # figures in the description
    safe("example fostered", lambda: simple([{"age": 35, "employment_income": 12000}, {"age": 6}, {"age": 3, L: True, "childcare_expenses": 6000}]))
    safe("born 31 Aug 2009, 6000", lambda: simple([{"age": 35, "employment_income": 12000}, {"age": 16, "date_of_birth": 20090831, "childcare_expenses": 6000}]))
    safe("children 3 and 17, 20000 on 3", lambda: simple([{"age": 35, "employment_income": 12000}, {"age": 3, "childcare_expenses": 20000}, {"age": 17}]))
    safe("child 3 alone, 20000", lambda: simple([{"age": 35, "employment_income": 12000}, {"age": 3, "childcare_expenses": 20000}]))
    for x in (0, 1000):
        for pay in (30_000, 35_000, 40_000, 45_000):
            safe(f"Scotland UC cap, 3yo 20000 + 17yo {x}, pay {pay}", lambda: simple([{"age": 35, "employment_income": pay, "weekly_hours": 35}, {"age": 3, "childcare_expenses": 20000}, {"age": 17, "childcare_expenses": x}], "SCOTLAND", ("universal_credit", DED, "council_tax_reduction"), council_tax=2000))
    for reg, pay, ex in (("WALES", 31000, {"age": 3, L: True, "childcare_expenses": 6000}), ("SCOTLAND", 32500, {"age": 3, L: True, "childcare_expenses": 6000}), ("WALES", 41500, {"age": 17, "childcare_expenses": 15000}), ("SCOTLAND", 43000, {"age": 17, "childcare_expenses": 15000})):
        safe(f"CTR home {reg} {pay}", lambda: simple([{"age": 35, "employment_income": pay, "weekly_hours": 35}, {"age": 6, "childcare_expenses": 2000}, ex], reg, ("universal_credit", DED, "council_tax_reduction", "tax_free_childcare"), council_tax=2000))
    for x in (0, 1000):
        for pay in range(12_000, 30_001, 3_000):
            safe(f"SCAP 17yo {x} pay {pay}", lambda: simple([{"age": 35, "employment_income": pay, "weekly_hours": 35}, {"age": 3, "childcare_expenses": 20000}, {"age": 17, "childcare_expenses": x}], "SCOTLAND", ("universal_credit", DED, "council_tax_reduction"), council_tax=2000))
    pytest.fail("TABLE\n" + "\n".join(T))
