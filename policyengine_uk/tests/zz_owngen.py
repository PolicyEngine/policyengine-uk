"""Homes drawn for the check. Tags with an underscore are the truth and aren't entered."""
import random
YEARS = (2018, 2022, 2024, 2025, 2026)
ORD = ["both_one_family", "lone_one_family", "both_apart", "lone_apart", "grown_siblings_under_15_older", "step_family", "cohabiting_parents_entered", "over25_with_parents", "married_own_home", "cohabiting_25plus_own_home", "couple_with_children", "lone_student_parent_own_home", "alone_25plus", "two_students_with_parents", "lone_parent_20plus_older_entered"]
RARE = ["cohab_u25_at_own_parents", "cohab_u25_parents_elsewhere", "cohab_u25_parents_elsewhere_entered", "cohab_u25_at_partners_parents", "cohab_u25_with_child", "cohab_25plus_at_own_parents", "married_u25_at_own_parents", "brother_15_19_older", "brother_20_24_older", "gen3_one_family_mother_20plus", "gen3_one_family_mother_15_19", "gen3_one_family_mother_flagged", "gen3_grandparents_apart", "gen3_three_families", "own_child_16_21_own_home", "own_child_16_21_at_grandparents", "own_child_and_sibling_at_grandparents", "own_child_and_grown_sibling_no_pay", "own_child_and_grown_sibling_working", "lone_15_19_older_no_entry", "lone_15_19_older_entered", "lone_entered_older_brother_claimant", "lone_entered_student_25plus", "lone_entered_two_students", "parents_36_50_older", "parent_over_50_older", "stepparent_10_14_one_family", "stepparent_10_14_apart", "parents_16_19_apart_not_married", "cohab_partner_15plus_older", "both_students_cohabiting_at_parents", "partners_parents_away_and_sponsor", "partners_parents_away_only", "lone_older_brother_roles", "lone_student_25plus_roles", "lone_two_students_roles"]
def home(r, kind, y):
    m = lambda a, b: round(r.uniform(a, b), r.choice([0, 0, 2])); R = r.randint
    def adult(age, role="none", **k):
        p = dict(age=age, _r=role); x = r.random()
        if x < .75: p["employment_income"] = m(8000, 60000)
        elif x < .85: p["self_employment_income"] = m(4000, 45000)
        elif x < .92 and age > 54: p["private_pension_income"] = m(3000, 30000)
        if r.random() < .2: p["savings_interest_income"] = m(20, 5000)
        if r.random() < .12: p["dividend_income"] = m(100, 9000)
        if "employment_income" in p and r.random() < .25: p["personal_pension_contributions"] = m(200, 5000)
        if role in ("par", "partner") and r.random() < .05: p["in_HE"] = True
        return {**p, **k}
    def stu(lo=18, hi=24, **k):
        p = dict(age=R(lo, hi), in_HE=True, _s=1, _home=True, _indep=False)
        if r.random() < .6: p["employment_income"] = m(300, 16000)
        if r.random() < .12: p["savings_interest_income"] = m(10, 2500)
        if r.random() < .25: p.update(travel_grant_clinical_placement=True, travel_grant_income_assessed_support=True, travel_grant_eligible_expenses=2500)
        return {**p, **k}
    def sib(age, role="sib"):
        p = dict(age=age, _r=role, _d=True)
        if age >= 18:
            x = r.random()
            if x < .25: p["in_HE"] = True
            elif x < .4 and age < 20: p["is_in_non_advanced_education"] = True
            elif x < .5: pass
            else: p["employment_income"] = m(6000, 26000); p["_d"] = False
        return p
    def sibs(st, top=17, lo=0): return [sib(R(lo, top)) for _ in range(r.choice([0, 0, 1, 1, 2]))]
    def pair(st, lo=22, hi=40, role="par"):
        g = st["age"] + R(lo, hi); return [adult(g, role), adult(max(st["age"] + 19, g - R(0, 7)), role)]
    tenure = r.choice([None, "OWNED_WITH_MORTGAGE", "RENT_FROM_COUNCIL"]); married = None
    def some(st, top=17): return pair(st) + sibs(st, top) if r.random() < .65 else [adult(st["age"] + R(20, 40), "par")] + sibs(st, top)
    F = lambda p: p.update(is_parent=True) or p
    base = dict(partners_parents_away_and_sponsor="cohab_u25_at_partners_parents", partners_parents_away_only="cohab_u25_at_partners_parents", lone_older_brother_roles="lone_entered_older_brother_claimant", lone_student_25plus_roles="lone_entered_student_25plus", lone_two_students_roles="lone_entered_two_students").get(kind)
    if base:
        h = home(r, base, y); P = [p for u in h["units"] for p in u]; s = P[h["s"]]
        if kind.startswith("partners"):
            s["maintenance_loan_living_arrangement"] = "AWAY_IN_LONDON" if h["region"] == "LONDON" else "AWAY_OUTSIDE_LONDON"
            if kind.endswith("sponsor"): s["maintenance_loan_sponsor_income"] = s["_else"]
        else:
            for p in P: p["is_claimant_or_partner"] = p.get("_r") == "par"
            h["married"] = None
        return dict(h, kind=kind)
    if kind == "both_one_family": s = stu(); U = [pair(s) + sibs(s) + [s]]
    elif kind == "lone_one_family": s = stu(); U = [[adult(s["age"] + R(20, 40), "par")] + sibs(s) + [s]]
    elif kind == "both_apart": s = stu(); U = [pair(s) + sibs(s), [s]]
    elif kind == "lone_apart": s = stu(); U = [[adult(s["age"] + R(16, 40), "par")] + sibs(s), [s]]
    elif kind == "grown_siblings_under_15_older":
        s = stu(); b = [sib(s["age"] + R(-1, 14)) for _ in range(R(1, 2))]; top = max(q["age"] for q in b); n = R(1, 2)
        ps = [adult(top + R(20, 28), "par") for _ in range(n)]; a = r.random() < .5
        U = [ps + ([] if a else b) + sibs(s) + [s]] + ([[q] for q in b] if a else [])
    elif kind == "step_family":
        s = stu(); g = s["age"] + R(20, 32); q = max(s["age"] + 15, g + R(-12, 12)); f = [adult(g, "par"), adult(q, "par")] + sibs(s)
        U = [f + [s]] if r.random() < .6 else [f, [s]]
    elif kind == "cohabiting_parents_entered":
        s = stu(); f = pair(s) + sibs(s); a = r.random() < .5; U = [f, [s]] if a else [f + [s]]; married = [False] * len(U)
    elif kind == "over25_with_parents":
        s = stu(25, 38, _indep=True); f = some(s); U = [f + [s]] if r.random() < .5 else [f, [s]]
        if r.random() < .5: married = [sum(p["_r"] == "par" for p in f) == 2] + [False] * (len(U) - 1)
    elif kind == "married_own_home": s = stu(19, 50, _indep=True, _home=False); U = [[s, adult(max(18, s["age"] + R(-6, 9)), "partner")]]; married = r.choice([None, [True]])
    elif kind == "cohabiting_25plus_own_home": s = stu(25, 50, _indep=True, _home=False); U = [[s, adult(max(18, s["age"] + R(-6, 9)), "partner")]]; married = [False]
    elif kind == "couple_with_children":
        s = F(stu(20, 45, _indep=True, _home=False)); q = F(adult(max(19, s["age"] + R(-4, 6)), "partner")); U = [[s, q] + [dict(age=R(0, max(0, min(15, s["age"] - 18))), _r="own", _d=True) for _ in range(R(1, 3))]]; married = r.choice([None, [True]])
    elif kind == "lone_student_parent_own_home":
        s = F(stu(18, 48, _indep=True, _home=False)); U = [[s] + [dict(age=R(0, max(0, min(17, s["age"] - 18))), _r="own", _d=True) for _ in range(R(1, 2))]]; married = r.choice([None, [False]])
    elif kind == "alone_25plus": s = stu(25, 55, _indep=True, _home=False); U = [[s]]; married = r.choice([None, [False]])
    elif kind == "two_students_with_parents":
        s = stu(); q = dict(age=R(18, 24), in_HE=True, _r="sib", _d=True); q.update(employment_income=m(500, 9000)) if r.random() < .5 else 0
        a = max(s["age"], q["age"]); n = R(1, 2); f = [adult(a + R(21, 33), "par") for _ in range(n)] + sibs(s); U = r.choice([[f + [q, s]], [f, [q], [s]], [f + [q], [s]]])
    elif kind == "lone_parent_20plus_older_entered": s = stu(); a = r.random() < .5; f = [adult(s["age"] + R(20, 40), "par")] + sibs(s); U = [f, [s]] if a else [f + [s]]; married = [False] * len(U)
    elif kind in ("cohab_u25_at_own_parents", "married_u25_at_own_parents", "both_students_cohabiting_at_parents"):
        s = stu(); q = adult(max(18, s["age"] + R(-3, 10)), "partner"); f = some(s); U = [f, [q, s]]; married = [sum(p["_r"] == "par" for p in f) == 2, kind[0] == "m"]
        if kind[0] == "m": s["_indep"] = True
        if kind[0] == "b": U[1] = [dict(age=R(18, 24), in_HE=True, _r="partner"), s]
    elif kind.startswith("cohab_u25_parents_elsewhere"):
        s = stu(_home=False, _else=m(15000, 70000)); U = [[adult(max(18, s["age"] + R(-3, 10)), "partner"), s]]; married = [False]
        if kind.endswith("entered"): s["maintenance_loan_sponsor_income"] = s["_else"]
    elif kind == "cohab_u25_at_partners_parents": s = stu(_home=False, _else=m(15000, 70000)); U = [[adult(s["age"] + R(22, 38)), adult(s["age"] + R(22, 38))], [adult(max(18, s["age"] + R(-3, 5)), "partner"), s]]; married = [True, False]
    elif kind == "cohab_u25_with_child": s = F(stu(19, 24, _indep=True, _home=False)); U = [[F(adult(s["age"] + R(-1, 9))), s, dict(age=R(0, 4), _r="own", _d=True)]]; married = [False]
    elif kind == "cohab_25plus_at_own_parents": s = stu(25, 34, _indep=True); f = some(s); U = [f, [adult(s["age"] + R(-4, 8), "partner"), s]]; s["maintenance_loan_living_arrangement"] = "LIVING_WITH_PARENTS"; married = [sum(p["_r"] == "par" for p in f) == 2, False]
    elif kind.startswith("brother_"):
        lo, hi = (15, 19) if "15" in kind else (20, 24); s = stu(); b = s["age"] + R(lo, hi); g = b + R(20, 28); n = R(1, 2)
        U = [[adult(g, "par") for _ in range(n)] + [adult(b)], [s]] if r.random() < .5 else [[adult(g, "par") for _ in range(n)] + [adult(b)] + sibs(s) + [s]]
    elif kind.startswith("gen3"):
        s = stu(); lo, hi = (15, 19) if kind.endswith("15_19") else (20, 32); a = s["age"] + R(lo, hi); mo = adult(a, "par"); g = [adult(a + R(20, 30)) for _ in range(R(1, 2))]
        if kind.endswith("flagged"): F(mo)
        U = [g + [mo] + sibs(s) + [s]] if "one_family" in kind else [g, [mo] + sibs(s) + [s]] if "apart" in kind else [g, [mo] + sibs(s), [s]]
    elif kind.startswith("own_child"):
        s = F(stu(34, 42, _indep=True, childcare_grant_full_time_student=True)); g = [adult(s["age"] + R(20, 28)) for _ in range(R(1, 2))]
        big = lambda: dict(age=R(16, 21), _r="own", _d=True); small = lambda ro: dict(age=R(1, 12), _r=ro, _d=True, childcare_expenses=m(1000, 6000))
        if kind.endswith("own_home"): s["_home"] = False; U = [[s, big()] + ([small("own")] if r.random() < .5 else [])]
        elif "16_21" in kind: U = [g + [s, big(), small("none")]]; 
        elif "and_sibling" in kind: q = small("none"); U = [g + [s, small("own"), q]]
        else:
            b = dict(age=R(18, s["age"] - 15), _r="none"); b.update(employment_income=m(6000, 25000)) if kind.endswith("working") else 0; U = [g + [s, small("own"), b]]
    elif kind.startswith("lone_15_19"): s = stu(); U = [[adult(s["age"] + R(15, 19), "par")] + sibs(s) + [s]]; married = [False] if kind.endswith("entered") and "no_entry" not in kind else None
    elif kind == "lone_entered_older_brother_claimant": s = stu(18, 21); b = R(20, 24); b = max(b, s["age"] + 1); U = [[adult(b + R(16, 19), "par"), adult(b), s]]; married = [False]
    elif kind == "lone_entered_student_25plus": s = stu(25, 32, _indep=True); U = [[adult(s["age"] + R(16, 19), "par"), s]]; married = [False]
    elif kind == "lone_entered_two_students": s = stu(20, 23); U = [[adult(s["age"] + R(17, 19), "par"), dict(age=s["age"] + R(0, 1), in_HE=True, _r="sib", _d=True), s]]; married = [False]
    elif kind == "parents_36_50_older": s = stu(); f = [adult(s["age"] + R(38, 50), "par") for _ in range(R(1, 2))]; U = [f + [s]] if r.random() < .5 else [f, [s]]
    elif kind == "parent_over_50_older": s = stu(); f = [adult(s["age"] + R(51, 60), "par")]; U = [f + [s]] if r.random() < .5 else [f, [s]]
    elif kind.startswith("stepparent"): s = stu(); g = s["age"] + R(19, 24); f = [adult(g, "par"), adult(s["age"] + R(10, 14), "par")]; U = [f + [s]] if kind.endswith("family") else [f, [s]]
    elif kind == "parents_16_19_apart_not_married": s = stu(); a = s["age"] + R(15, 24); f = [adult(a + R(15, 19), "par"), adult(a, "par")]; U = [f + [s]] if r.random() < .5 else [f, [s]]; married = [False] * len(U)
    elif kind == "cohab_partner_15plus_older": s = stu(_home=False, _else=m(15000, 70000)); U = [[adult(s["age"] + R(15, 19), "partner"), s]]; married = [False]
    flat = [p for u in U for p in u]; london = r.random() < .2
    return dict(kind=kind, year=y, units=U, married=married, tenure=tenure, region="LONDON" if london else "NORTH_WEST", s=next(i for i, p in enumerate(flat) if p.get("_s")))
def homes(seed=551203, n_ord=100, n_rare=40):
    r = random.Random(seed)
    return [dict(home(r, k, YEARS[i % 5]), rare=k in RARE) for ks, n in ((ORD, n_ord), (RARE, n_rare)) for k in ks for i in range(n)]
