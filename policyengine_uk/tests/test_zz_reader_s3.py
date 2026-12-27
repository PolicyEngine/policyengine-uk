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


def test_ages():
    t = ["order " + " / ".join(V)]
    for old, young in ((55, 30), (45, 25), (44, 25)):
        for pay in (1000, 12000):
            for who in ("young", "old", "child"):
                for sup in ("none", "parents flagged", "supplied"):
                    k = {"none": {}, "parents flagged": {"is_parent": True}, "supplied": {"is_claimant_or_partner": True}}[sup]
                    n = {"none": {}, "parents flagged": {"is_parent": False}, "supplied": {"is_claimant_or_partner": False}}[sup]
                    if who != "young" and (old, pay) != (55, 1000):
                        continue
                    c = lambda w: {"childcare_expenses": 6000} if w == who else {}
                    t += go(f"{old}/{young} pay {pay} costs on {who}, {sup}", [([dict(age=old, employment_income=12000, **c("old"), **k), dict(age=young, employment_income=pay, **c("young"), **k), dict(age=4, **c("child"), **n)], {}, {})])
    pytest.fail("T\n" + "\n".join(t), pytrace=False)
