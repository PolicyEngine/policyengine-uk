import numpy as np
import pytest

from policyengine_uk import Simulation

LA = "is_looked_after_by_local_authority"
DEP = "is_dependent_child_for_student_support"
SEN = "childcare_grant_child_has_special_educational_needs"
SHOW = ["uc_childcare_element", "childcare_grant", "parents_learning_allowance", "tax_free_childcare", "universal_credit", "household_net_income"]
Y = 2026


def adult(pay=3600, student=True, **k):
    return dict(age=30, employment_income=pay, is_parent=True, is_claimant_or_partner=True, childcare_grant_full_time_student=student,
                current_education="TERTIARY" if student else "NOT_IN_EDUCATION", **k)


def child(age, cost=0, la=False, **k):
    return dict(age=age, childcare_expenses=cost, **({LA: True} if la else {}), is_parent=False, is_claimant_or_partner=False,
                current_education="POST_SECONDARY" if age > 15 else "PRIMARY", childcare_grant_full_time_student=False, **k)


def sit(cases, y=Y):
    P, B, H = {}, {}, {}
    for i, fams in enumerate(cases):
        fams = fams if isinstance(fams, list) else [fams]
        mem = []
        hh = {}
        for b, (people, bf, *more) in enumerate(fams):
            names = [f"p{i}_{b}_{j}" for j in range(len(people))]
            for n, f in zip(names, people):
                P[n] = {q: {y: v} for q, v in f.items()}
            B[f"b{i}_{b}"] = {"members": names, **{q: {y: v} for q, v in {"would_claim_uc": True, **bf}.items()}}
            mem += names
            hh.update(more[0] if more else {})
        H[f"h{i}"] = {"members": mem, **{q: {y: v} for q, v in {"region": "LONDON", **hh}.items()}}
    return {"people": P, "benunits": B, "households": H}


def values(s, y=Y):
    ps, cols = s.populations, []
    for v in SHOW:
        x = np.asarray(s.calculate(v, y), float)
        e = s.tax_benefit_system.get_variable(v).entity.key
        pid = ps["household"].members_entity_id
        if e == "benunit":
            first = {}
            for i, bb in enumerate(ps["benunit"].members_entity_id):
                first.setdefault(int(bb), int(pid[i]))
            pid = np.array([first[i] for i in range(len(x))])
        if e != "household":
            x = np.bincount(pid, weights=x, minlength=ps["household"].count)
        cols.append(x)
    return np.stack(cols, 1)


def table(title, named, y=Y, **k):
    try:
        s = Simulation(situation=sit(list(named.values()), y), **k)
        v = values(s, y)
        return [f"{title} | {n}: " + " / ".join(f"{x:.2f}" for x in row) for n, row in zip(named, v)]
    except Exception as e:
        return [f"{title}: ERR {type(e).__name__} {str(e)[:250]}"]


A2 = [adult(), adult()]
OWN, FOS = child(6), child(3, 20800, True)


def test_one():
    t = ["order " + " / ".join(SHOW)]
    C = {
        "base": (A2 + [OWN, FOS], {}),
        "no uc childcare claim": (A2 + [OWN, FOS], {"would_claim_uc_childcare": False}),
        "no uc claim": (A2 + [OWN, FOS], {"would_claim_uc": False}),
        "no uc claim, own costs": (A2 + [child(6, 20800), child(3, 0, True)], {"would_claim_uc": False}),
        "nobody works": ([adult(0), adult(0)] + [OWN, FOS], {}),
        "nobody works 5200": ([adult(0), adult(0)] + [OWN, child(3, 5200, True)], {}),
        "one works": ([adult(3600), adult(0)] + [OWN, FOS], {}),
        "each earns 1": ([adult(1), adult(1)] + [OWN, FOS], {}),
        "each earns 1, own costs": ([adult(1), adult(1)] + [child(6, 20800)], {}),
        "nobody works, own costs": ([adult(0), adult(0)] + [child(6, 20800)], {}),
        "foster only child": (A2 + [FOS], {}),
        "lone, foster only child": ([adult(3600), FOS], {}),
        "lone, own+foster": ([adult(3600), OWN, FOS], {}),
        "lone, no costs, foster only": ([adult(3600), child(3, 0, True)], {}),
        "own 1 pound": (A2 + [child(6, 1), FOS], {}),
        "own 5200 foster 5200": (A2 + [child(6, 5200), child(3, 5200, True)], {}),
        "own 5200 only": (A2 + [child(6, 5200), child(3, 0, True)], {}),
        "costs on parent": ([adult(childcare_expenses=20800), adult(), OWN, child(3, 0, True)], {}),
        "capital 20000": (A2 + [OWN, FOS], {}, {"savings": 20000}),
        "one pays 14000": ([adult(14000), adult(0)] + [OWN, FOS], {}),
        "one not student 28000": ([adult(3600), adult(28000, False)] + [OWN, FOS], {}),
        "foster 1 pound": (A2 + [OWN, child(3, 1, True)], {}),
        "foster 0": (A2 + [OWN, child(3, 0, True)], {}),
        "sen foster 16": (A2 + [OWN, child(16, 20800, True, **{SEN: True})], {}),
        "sen own 16, foster 3": (A2 + [child(16, 5200, **{SEN: True}), FOS], {}),
        "sen own 15 no costs, foster": (A2 + [child(15, 0, **{SEN: True}), FOS], {}),
        "older own 17 + foster": (A2 + [child(17, 5200), FOS], {}),
        "older own 17 costs, own 6": (A2 + [OWN, child(17, 5200)], {}),
        "own 6, foster 0, older 17 costs": (A2 + [OWN, child(3, 0, True), child(17, 5200)], {}),
        "kin unflagged": (A2 + [OWN, child(3, 20800)], {}),
        "adopted": (A2 + [OWN, child(3, 20800, is_placed_for_adoption=True)], {}),
        "negative foster": (A2 + [OWN, child(3, -500, True)], {}),
        "two families": [(A2 + [OWN, FOS], {}), ([adult(), child(5, 5200)], {})],
        "two families, second doesn't claim": [(A2 + [OWN, FOS], {}), ([adult(), child(5, 5200, True), child(7)], {"would_claim_uc_childcare": False})],
        "pla one student": ([adult(3600), adult(0, False), child(3, 0, True)], {}),
    }
    t += table("hand", C)
    t += table("2018", {k: C[k] for k in ["base", "nobody works", "foster only child", "own 5200 only"]}, 2018)
    pytest.fail("T\n" + "\n".join(t), pytrace=False)


def test_two():
    t = []

    def dep(people, own=None, fos=None):
        out = []
        for f in people:
            v = fos if f.get(LA) else own if f["age"] < 18 else (False if own is not None and fos is not None else None)
            out.append({**f, DEP: v} if v is not None else f)
        return out

    B = A2 + [OWN, FOS]
    other = ([adult(9000, False), child(9)], {})
    t += table("dep all, foster false", {"home": (dep(B, True, False), {})})
    t += table("dep all, foster true", {"home": (dep(B, True, True), {}), "own5200": (dep(A2 + [child(6, 5200), FOS], True, True), {})})
    t += table("dep own only", {"home": (dep(B, True, None), {}), "other home, own costs": (A2 + [child(6, 5200)], {"would_claim_uc_childcare": False})})
    t += table("dep foster only true", {"home": (dep(B, None, True), {})})
    t += table("dep entered in another home only", {"home": (B, {}), "other": (dep(other[0], True), {})})
    t += table("element entered 0", {"home": (B, {"uc_childcare_element": 0.0})})
    t += table("element entered 0 elsewhere", {"home": (B, {}), "other": (other[0], {"uc_childcare_element": 0.0})})
    t += table("element entered 5000 elsewhere", {"home": (B, {}), "other": (other[0], {"uc_childcare_element": 5000.0})})
    t += table("max entered 0", {"home": (B, {"uc_maximum_childcare_element_amount": 0.0})})
    t += table("max entered 5000", {"home": (B, {"uc_maximum_childcare_element_amount": 5000.0})})
    span = "2016-01-01.2100-12-31"
    e = "gov.dwp.universal_credit.elements.childcare."
    H = {"base": (B, {}), "foster only": (A2 + [FOS], {}), "own costs": (A2 + [child(6, 5200), child(3, 0, True)], {})}
    t += table("reform rate 0", H, reform={e + "coverage_rate": {span: 0.0}})
    t += table("reform rate 1", H, reform={e + "coverage_rate": {span: 1.0}})
    t += table("reform max 0", H, reform={e + "cap.1": {span: 0.0}, e + "cap.2": {span: 0.0}})
    try:
        s = Simulation(situation=sit(list(H.values())))
        for nm, c in (("clone", s.clone()), ("branch", s.get_branch("x"))):
            t += [f"{nm} | {n}: " + " / ".join(f"{x:.2f}" for x in r) for n, r in zip(H, values(c))]
        t.append("mtr " + str(np.round(s.calculate("marginal_tax_rate", Y), 3).tolist()))
        s2 = Simulation(situation=sit(list(H.values())))
        for y in (2027, 2029):
            t += [f"built 2026 read {y} | {n}: " + " / ".join(f"{x:.2f}" for x in r) for n, r in zip(H, values(s2, y))]
        s3 = Simulation(situation=sit([(dep(B, True, False), {}), (dep(B, True, True), {})]))
        for y in (2026, 2027):
            t += [f"dep built 2026 read {y} | {n}: " + " / ".join(f"{x:.2f}" for x in r) for n, r in zip(("false", "true"), values(s3, y))]
        s4 = Simulation(situation=sit(list(H.values())))
        s4.tax_benefit_system.neutralize_variable("uc_childcare_element")
        t += [f"neutral | {n}: " + " / ".join(f"{x:.2f}" for x in r) for n, r in zip(H, values(s4))]
    except Exception as x:
        t.append(f"ERR {type(x).__name__} {str(x)[:300]}")
    pytest.fail("T\n" + "\n".join(t), pytrace=False)


def test_sweeps():
    """one more pound of pay or costs: where does the grant jump"""
    t = []
    pays = [0, 1, 100, 1000, 3000, 5000, 7000, 9000, 11000, 13000, 14000, 14400, 14500, 15000, 16000, 18000, 20000, 24000, 28000, 32000]
    t += table("pay (one parent, other 1)", {str(p): ([adult(p), adult(1)] + [OWN, FOS], {}) for p in pays})
    t += table("own costs, pay", {str(p): ([adult(p), adult(1)] + [child(6, 20800), child(3, 0, True)], {}) for p in pays[::3]})
    t += table("foster costs", {str(c): (A2 + [OWN, child(3, c, True)], {}) for c in [0, 0.5, 1, 100, 1000, 10000, 24000]})
    t += table("own costs beside foster 20800", {str(c): (A2 + [child(6, c), FOS], {}) for c in [0, 0.004, 0.01, 1, 100, 10000]})
    pytest.fail("T\n" + "\n".join(t), pytrace=False)
