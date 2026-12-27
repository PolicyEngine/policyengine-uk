import numpy as np
import pytest

from policyengine_uk import Simulation

LA = "is_looked_after_by_local_authority"
DEP = "is_dependent_child_for_student_support"
F = "is_before_first_september_following_16th_birthday"
V = ["uc_childcare_element", "universal_credit", "council_tax_reduction_working_age_childcare_deduction", "council_tax_reduction", "childcare_grant", "parents_learning_allowance", "household_net_income"]


def go(label, fams, y=2025):
    """fams: list of (people, benunit facts, household facts); each its own home; prints every home"""
    P, B, H = {}, {}, {}
    for i, (ps, b, h) in enumerate(fams):
        m = [f"p{i}_{j}" for j in range(len(ps))]
        for n, f in zip(m, ps):
            P[n] = {k: {y: v} for k, v in f.items()}
        B[f"b{i}"] = {"members": m, **{k: {y: v} for k, v in {"would_claim_uc": True, **b}.items()}}
        H[f"h{i}"] = {"members": m, **{k: {y: v} for k, v in {"region": "LONDON", **h}.items()}}
    try:
        s = Simulation(situation={"people": P, "benunits": B, "households": H})
        out = []
        for v in V:
            x = np.asarray(s.calculate(v, y), float)
            if s.tax_benefit_system.get_variable(v).entity.key == "person":
                x = np.bincount(s.populations["household"].members_entity_id, weights=x, minlength=len(fams))
            out.append(x)
        return [f"{label} [{i}] " + " / ".join(f"{x[i]:.2f}" for x in out) for i in range(len(fams))]
    except Exception as e:
        return [f"{label} ERR {type(e).__name__} {str(e)[:200]}"]


def test_words():
    a = lambda pay, age=35, **k: dict(age=age, employment_income=pay, **k)
    c = lambda age, cost=0, **k: dict(age=age, childcare_expenses=cost, **k)
    t = ["order " + " / ".join(V)]
    t += go("one household", [([a(12000), c(6), c(3, 6000, **{LA: True})], {}, {})])
    t += go("17yo 1 Sep 2008 1200", [([a(12000), c(17, 1200, date_of_birth=20080901)], {}, {}), ([a(9000), {"age": 16, F: True}], {}, {})])
    t += go("17yo + 3yo 20000", [([a(12000), c(3, 20000), c(17, date_of_birth=20080801)], {}, {}), ([a(12000), c(3, 20000)], {}, {})])
    t += go("born 31 Aug 2009", [([a(12000), c(16, 6000, date_of_birth=20090831)], {}, {})])
    for sup in (0, 1):
        k = dict(is_claimant_or_partner=True) if sup else {}
        n = dict(is_claimant_or_partner=False) if sup else {}
        t += go(f"55/30 supplied {sup}", [([a(12000, 55, **k), a(12000, 30, childcare_expenses=6000, **k), c(4, **n)], {}, {})])
    t += go("Scotland 20000", [([a(24000, weekly_hours=37), c(5, 20000)], {}, {"region": "SCOTLAND", "council_tax": 2000}), ([a(24000, weekly_hours=37), c(5, 20000), c(17, 1000, date_of_birth=20080801)], {}, {"region": "SCOTLAND", "council_tax": 2000})])
    t += go("in_work elsewhere", [([a(12000), c(6, 6000)], {}, {}), ([a(9000, in_work=True), c(9)], {}, {})])
    for y in (2016, 2019, 2025):
        d = dict(dla_m_category="LOWER") if y < 2025 else dict(dla_m=1500)
        t += go(f"dla {y}", [([a(24000, weekly_hours=37), c(9, 2000), c(16, 5000, date_of_birth=(y - 16) * 10000 + 401, **d)], {"would_claim_uc": False}, {"region": "SCOTLAND", "council_tax": 2000})], y)
    st = dict(is_parent=True, current_education="TERTIARY", childcare_grant_full_time_student=True, is_claimant_or_partner=True)
    kid = dict(is_parent=False, is_claimant_or_partner=False, childcare_grant_full_time_student=False)
    fam = lambda own, fos: [a(3600, 30, **st), a(3600, 30, **st), c(6, **kid, **own), c(3, 5200, **{LA: True}, **kid, **fos)]
    no = {"would_claim_uc_childcare": False}
    t += go("claim declined", [(fam({}, {}), no, {})], 2026)
    t += go("claim declined, dep false", [([{**p, DEP: p["age"] == 6} for p in fam({}, {})], no, {})], 2026)
    t += go("foster only, dep false", [([{**p, DEP: False} for p in fam({}, {}) if p["age"] != 6], {}, {})], 2026)
    t += go("foster only", [([p for p in fam({}, {}) if p["age"] != 6], {}, {})], 2026)
    for y in (2017, 2020, 2023, 2025, 2030):
        t += go(f"lone student, foster only {y}", [([a(3600, 30, **st), c(3, 5200, **{LA: True}, **kid)], {}, {})], y)
    t += go("Wales 32000", [([a(32000, weekly_hours=37), c(6, 2000), c(3, 6000, **{LA: True})], {}, {"region": "WALES", "council_tax": 3500})])
    pytest.fail("T\n" + "\n".join(t), pytrace=False)
