"""Homes under Known limits, 2024/25 in the North West: as entered, and with the entry that settles them."""
import json, sys
Y = 2024
P = lambda age, pay=0, **k: dict(age=age, employment_income=pay, **k)
S = lambda age, pay=0, **k: P(age, pay, in_HE=True, **k)
HOME = dict(maintenance_loan_living_arrangement="LIVING_WITH_PARENTS"); AWAY = dict(maintenance_loan_living_arrangement="AWAY_OUTSIDE_LONDON")
I = lambda x: dict(maintenance_loan_household_income=x); SP = lambda x: dict(maintenance_loan_sponsor_income=x)
C = lambda v: dict(is_claimant_or_partner=v)
f, m = P(48, 30000), P(46, 20000); ff, mm = P(48, 30000, **C(True)), P(46, 20000, **C(True))
pen = lambda age, x: P(age, private_pension_income=x); kid = lambda age, **k: P(age, **k)
fa = dict(is_parent=True); g66, g64 = pen(66, 9000), P(64); g66r, g64r = pen(66, 9000) | C(False), P(64, **C(False))
# name: (law, units, tenure, married, [entries as (label, units, tenure, married)])
E = {
"private let": (5716, [[P(50, 45000)], [S(20)]], "RENT_PRIVATELY", None, [("home", [[P(50, 45000)], [S(20, **HOME)]], "RENT_PRIVATELY", None)]),
"private let, pay 30000": (5716, [[P(50, 45000)], [S(20, 30000)]], "RENT_PRIVATELY", None, [("home", [[P(50, 45000)], [S(20, 30000, **HOME)]], "RENT_PRIVATELY", None)]),
"private let, away in term": (7450, [[P(50, 44000)], [S(20, 14000, **AWAY)]], "RENT_PRIVATELY", None, [("sponsor", [[P(50, 44000)], [S(20, 14000, **AWAY, **SP(44000))]], "RENT_PRIVATELY", None)]),
"parents elsewhere, pay 30000": (6573, [[S(20, 30000)]], None, None, [("sponsor", [[S(20, 30000, **SP(50000))]], None, None)]),
"unmarried couple alone": (6573, [[P(23, 30000), S(22, 20000)]], None, [False], [("sponsor", [[P(23, 30000), S(22, 20000, **SP(50000))]], None, [False])]),
"parent 52 older": (5716, [[pen(72, 45000)], [S(20)]], None, None, [("sponsor+home", [[pen(72, 45000)], [S(20, **SP(45000), **HOME)]], None, None), ("income+home", [[pen(72, 45000)], [S(20, **I(45000), **HOME)]], None, None), ("income", [[pen(72, 45000)], [S(20, **I(45000))]], None, None)]),
"parent 52 older, pay 30000": (5716, [[P(71, 45000)], [S(20, 30000)]], None, None, [("sponsor+home", [[P(71, 45000)], [S(20, 30000, **SP(45000), **HOME)]], None, None)]),
"adoptive mother 14 older council, pay 32000": (5861, [[P(34, 44000)], [S(20, 32000)]], "RENT_FROM_COUNCIL", None, [("sponsor+home", [[P(34, 44000)], [S(20, 32000, **SP(44000), **HOME)]], "RENT_FROM_COUNCIL", None)]),
"mother 50 and brother 36 council": (5716, [[P(50, 45000)], [P(36, 30000)], [S(20)]], "RENT_FROM_COUNCIL", None, [("sponsor+home", [[P(50, 45000)], [P(36, 30000)], [S(20, **SP(45000), **HOME)]], "RENT_FROM_COUNCIL", None)]),
"father 60 and mother 58 apart council": (4993, [[P(60, 30000)], [P(58, 20000)], [S(20)]], "RENT_FROM_COUNCIL", None, [("sponsor+home", [[P(60, 30000)], [P(58, 20000)], [S(20, **SP(50000), **HOME)]], "RENT_FROM_COUNCIL", None)]),
"mother 50 and brother 36, home entered, pay 10000": (5716, [[P(50, 45000)], [P(36, 20000)], [S(20, 10000, **HOME)]], "OWNED_OUTRIGHT", None, [("sponsor", [[P(50, 45000)], [P(36, 20000)], [S(20, 10000, **HOME, **SP(45000))]], "OWNED_OUTRIGHT", None)]),
"release pay": (8035, [[P(32, 25000), S(30, 15000)]], None, None, [("income", [[P(32, 25000), S(30, 15000, **I(40000))]], None, None)]),
"self support": (8610, [[P(60, 50000)], [S(23)]], "RENT_FROM_COUNCIL", None, [("self", [[P(60, 50000)], [S(23, maintenance_loan_self_supported=True)]], "RENT_FROM_COUNCIL", None)]),
"own baby": (10158, [[f, m, kid(1), S(20)]], None, None, [("is_parent", [[f, m, kid(1), S(20, **fa)]], None, None)]),
"partner's parents": (10227, [[f, m], [P(23, 15000), S(22)]], None, None, [("away", [[f, m], [P(23, 15000), S(22, **AWAY)]], None, None)]),
"25+ couple at parents' home, pay": (8610, [[f, m], [P(27, 15000), S(26, 8000)]], None, None, [("home", [[f, m], [P(27, 15000), S(26, 8000, **HOME)]], None, None)]),
"25+ couple partner 34000 at parents' home, pay 8000": (7308, [[f, m], [P(27, 34000), S(26, 8000)]], None, None, [("home", [[f, m], [P(27, 34000), S(26, 8000, **HOME)]], None, None)]),
"landlord": (10227, [[P(60, 45000)], [S(20)]], None, None, [("lodger", [[P(60, 45000)], [S(20, rent_paid_as_lodger=6000)]], None, None)]),
"unrelated adult": (10227, [[P(60, 45000)], [S(20)]], "RENT_FROM_COUNCIL", None, [("away", [[P(60, 45000)], [S(20, **AWAY)]], "RENT_FROM_COUNCIL", None), ("away+income", [[P(60, 45000)], [S(20, **AWAY, **I(0))]], "RENT_FROM_COUNCIL", None)]),
"mother 38, student 20": (7887, [[P(38, 30000), S(20, 8000)]], None, None, [("married", [[P(38, 30000), S(20, 8000)]], None, [False])]),
"mother 38, student 20, child 8": (8050, [[P(38, 30000, **fa), kid(8), S(20, 8000)]], None, None, [("married", [[P(38, 30000, **fa), kid(8), S(20, 8000)]], None, [False]), ("roles", [[P(38, 30000, **C(True)), kid(8, **C(False)), S(20, 8000, **C(False))]], None, None)]),
"mother 34, student 19": (7887, [[P(34, 30000), S(19, 8000)]], None, None, [("married", [[P(34, 30000), S(19, 8000)]], None, [False])]),
"partner 22 older": (7304, [[P(48, 45000), S(26)]], None, None, [("roles", [[P(48, 45000, **C(True)), S(26, **C(True))]], None, None)]),
"head, pay 30000": (4993, [[f, m], [S(20, 30000, is_household_head=True)]], None, None, [("home", [[f, m], [S(20, 30000, is_household_head=True, **HOME)]], None, None)]),
"loan eligible only, pay 8000": (4993, [[f, m, P(20, 8000, maintenance_loan_eligible=True)]], None, None, [("in_HE", [[f, m, S(20, 8000)]], None, None), ("home", [[f, m, P(20, 8000, maintenance_loan_eligible=True, **HOME)]], None, None)]),
"parents 62 and 40": (4993, [[P(62, 20000), P(40, 30000), S(19, 8000)]], "RENT_FROM_COUNCIL", None, [("roles", [[P(62, 20000, **C(True)), P(40, 30000, **C(True)), S(19, 8000, **C(False))]], "RENT_FROM_COUNCIL", None)]),
"parents 54 flagged and 33": (4993, [[P(54, 30000, **fa), P(33, 20000), S(19, 8000)]], None, None, [("roles", [[P(54, 30000, **C(True)), P(33, 20000, **C(True)), S(19, 8000, **C(False))]], None, None), ("home", [[P(54, 30000, **fa), P(33, 20000), S(19, 8000, **HOME)]], None, None)]),
"one of two parents flagged": (4993, [[P(51, 30000, **fa), P(35, 20000), S(19, 8000)]], None, None, [("both flagged", [[P(51, 30000, **fa), P(35, 20000, **fa), S(19, 8000)]], None, None), ("home", [[P(51, 30000, **fa), P(35, 20000), S(19, 8000, **HOME)]], None, None)]),
"mother 57 and stepfather 36, student 24 apart": (4993, [[P(57, 30000), P(36, 20000)], [S(24)]], None, None, [("roles", [[P(57, 30000, **C(True)), P(36, 20000, **C(True))], [S(24, **C(True))]], None, None)]),
"brother 39": (7887, [[P(60, 30000), P(58), P(39, 5000), S(19, 8000)]], None, None, [("roles", [[P(60, 30000, **C(True)), P(58, **C(True)), P(39, 5000, **C(False)), S(19, 8000, **C(False))]], None, None)]),
"brother 36 beside lone father 55": (7887, [[P(55, 30000), P(36, 5000), S(19, 8000)]], None, None, [("roles", [[P(55, 30000, **C(True)), P(36, 5000, **C(False)), S(19, 8000, **C(False))]], None, None)]),
"mother 37 with her parents": (5716, [[pen(58, 9000), P(56), P(37, 45000), S(19)]], None, None, [("roles", [[pen(58, 9000) | C(False), P(56, **C(False)), P(37, 45000, **C(True)), S(19, **C(False))]], None, None), ("flag", [[pen(58, 9000), P(56), P(37, 45000, **fa), S(19)]], None, None)]),
"mother 40 with her parents": (5716, [[pen(62, 9000), P(60), P(40, 45000), S(19)]], None, None, [("roles", [[pen(62, 9000) | C(False), P(60, **C(False)), P(40, 45000, **C(True)), S(19, **C(False))]], None, None)]),
"moved in parent of 60": (10227, [[P(60)], [S(30)]], "RENT_FROM_COUNCIL", None, [("away", [[P(60)], [S(30, **AWAY)]], "RENT_FROM_COUNCIL", None)]),
"grandparents, two children": (6055, [[g66, g64, P(32, 45000, **fa), kid(5), kid(2), S(30, **fa)]], None, None, [("income", [[g66, g64, P(32, 45000, **fa), kid(5), kid(2), S(30, **fa, **I(42740))]], None, None)]),
"grandparents, partner unflagged": (5881, [[g66, g64, P(32, 45000), kid(2), S(30, **fa)]], None, None, [("is_parent", [[g66, g64, P(32, 45000, **fa), kid(2), S(30, **fa)]], None, None), ("income", [[g66, g64, P(32, 45000), kid(2), S(30, **fa, **I(43870))]], None, None)]),
"grandparents, sister with child": (10158, [[g66, g64, P(32, 45000, **fa), kid(5), kid(2), S(30, **fa)]], None, None, [("income", [[g66, g64, P(32, 45000, **fa), kid(5), kid(2), S(30, **fa, **I(0))]], None, None)]),
"sister with a child, student 28": (8610, [[P(60, 20000), P(58), P(32, 10000, **fa), kid(4), S(28)]], None, None, [("apart", [[P(60, 20000), P(58), S(28)], [P(32, 10000, **fa), kid(4)]], None, None)]),
"sister with a child, student 20": (4993, [[P(48, 30000), P(46, 20000), P(24, 5000, **fa), kid(3), S(20, 8000)]], None, None, [("apart", [[P(48, 30000), P(46, 20000), S(20, 8000)], [P(24, 5000, **fa), kid(3)]], None, None)]),
"sister 21 studies, own money": (4993, [[f, m, S(21, savings_interest_income=8000), S(19)]], None, None, [("income", [[f, m, S(21, savings_interest_income=8000), S(19, **I(50000))]], None, None)]),
"brother 20 on 2500, parents 44000": (6024, [[P(48, 31000), P(46, 13000), P(20, 2500), S(21, 8000)]], None, None, [("income", [[P(48, 31000), P(46, 13000), P(20, 2500), S(21, 8000, **I(42870))]], None, None)]),
"brother 20 on 2500, apart": (6024, [[P(48, 31000), P(46, 13000), P(20, 2500)], [S(21, 8000)]], None, None, []),
"partner studies without award": (7304, [[P(32, 45000, in_HE=True), S(30)]], None, None, [("income", [[P(32, 45000, in_HE=True), S(30, **I(45000))]], None, None)]),
"one term at home": (9688, [[P(48, 15000), P(46, 10000), S(20)]], None, None, [("loan", [[P(48, 15000), P(46, 10000), S(20, maintenance_loan=9688)]], None, None)]),
"married entered for another family only": (7304, [[P(32, 45000), S(24)], [P(27), P(28)]], None, [None, True], [("both", [[P(32, 45000), S(24)], [P(27), P(28)]], None, [True, True])]),
"no entry of married": (7304, [[P(32, 45000), S(24)], [P(27), P(28)]], None, None, []),
"roles for one home only, partner": (7304, [[P(32, 45000), S(30)], [P(50, **C(True))]], None, None, []),
"unmarried partner 18 older, parents elsewhere": (6573, [[P(40, 45000), S(22)]], None, [False], [("sponsor+away", [[P(40, 45000), S(22, **SP(50000), **AWAY)]], None, [False])]),
}
GS = lambda age, **k: S(age, **fa, childcare_grant_full_time_student=True, **k)
u = [dict(f), dict(m)]
E.update({"X " + k: v for k, v in {
"one family, pay 8000": (4993, [[f, m, S(19, 8000)]], None, None, []), "apart, pay 8000": (4993, [[f, m], [S(19, 8000)]], None, None, []),
"council apart": (4993, [[f, m], [S(19)]], "RENT_FROM_COUNCIL", None, []), "sister of 10, pay 8000": (5156, [[f, m, P(10), S(19, 8000)]], None, None, []),
"student 26": (8610, [[f, m, S(26)]], None, None, []), "couple 2105": (10227, [[P(32, 25000), S(30, 2105)]], None, None, []),
"parent 60 owner": (5716, [[P(60, 45000)], [S(20)]], "OWNED_OUTRIGHT", None, []), "mother studies": (8610, [[P(48, 26000, in_HE=True)], [S(20)]], None, None, []),
"partner deficiency": (5842, [[P(32, 45000, dividend_income=10000, deficiency_relief=10000), S(30, 8000)]], None, None, []),
"couple beside grandparents": (5881, [[g66, g64, P(32, 45000, **fa), kid(2), S(30, **fa)]], None, None, []),
"unmarried couple at parents": (4993, [[P(50, 50000), P(48)], [P(23, 25000), S(22, 15000)]], None, [True, False], [("married", [[P(50, 50000), P(48)], [P(23, 25000), S(22, 15000)]], None, [True, True])]),
"brother 34": (7887, [[P(55, 30000), P(52), P(34, 5000), S(19, 8000)]], None, None, [("33", [[P(55, 30000), P(52), P(33, 5000), S(19, 8000)]], None, None)]),
"lone father, brother 34": (7887, [[P(55, 30000), P(34, 5000), S(19, 8000)]], None, None, []),
"stepfather 33": (4993, [[P(40, 30000), P(33, 20000), S(19, 8000)]], None, None, []),
"lone parent twice 3730": (7887, [[P(48, 30000), S(19)]], None, None, []), "pension 3731": (9789, [[P(32, 30000, personal_pension_contributions=2000), S(30)]], None, None, []), "loss 3736": (7304, [[P(32, 45000, trading_loss=10000), S(30)]], None, None, []),
"grants, child 4": (10158, [[P(58, 50000), P(56), P(4, childcare_expenses=4000), GS(34)]], None, None, []),
"grants, child 18 and brother 8": (10158, [[P(65, 50000), P(62), P(18), P(8, childcare_expenses=6000), GS(38)]], None, None, []),
"grants, child 4 and brother 20 on 20000": (10158, [[P(58, 50000), P(56), P(20, 20000), P(4, childcare_expenses=4000), GS(38)]], None, None, []),
"student profits 6000": (10227, [[P(32, 25000), S(30, self_employment_income=6000)]], None, None, []),
"roles left out": (7304, [[P(32, 45000), S(30)], [P(27, **C(True))]], None, None, []),
}.items()})
V = ("maintenance_loan_household_income", "maintenance_loan", "parents_learning_allowance", "childcare_grant")
def main(out):
    import policyengine_uk
    from policyengine_uk import Simulation
    old = "/main/" in policyengine_uk.__file__
    def one(units, tenure, married):
        units = [[{k: v for k, v in q.items() if not (old and k == "maintenance_loan_self_supported")} for q in u] for u in units]
        people = {f"{i}{j}": {k: {Y: v} for k, v in q.items()} for i, u in enumerate(units) for j, q in enumerate(u)}
        bu = {f"b{i}": dict(members=[f"{i}{j}" for j in range(len(u))], **({"is_married": {Y: married[i]}} if married and married[i] is not None else {})) for i, u in enumerate(units)}
        sim = Simulation(situation=dict(people=people, benunits=bu, households=dict(h=dict(members=list(people), region={Y: "NORTH_WEST"}, **({"tenure_type": {Y: tenure}} if tenure else {})))))
        who = max(j for j, q in enumerate(q for u in units for q in u) if q.get("in_HE") or q.get("maintenance_loan_eligible"))
        return [round(float(sim.calculate(v, Y)[who])) for v in V]
    res = {k: [law, one(u, t, w), [(lab, one(*x)) for lab, *x in ent]] for k, (law, u, t, w, ent) in E.items()}
    json.dump(dict(where=policyengine_uk.__file__, res=res), open(out, "w"))
def everything(out):
    """Every yearly variable for these homes, to list those that move."""
    import numpy as np
    from policyengine_uk import Simulation
    wide = {"maintenance_loan_living_arrangement", "maintenance_loan_household_income", "maintenance_loan_sponsor_income", "maintenance_loan_self_supported", "is_claimant_or_partner", "maintenance_loan"}
    res = {}
    for y in (2016, 2024, 2029):
        for w in (False, True):
            people, bus, houses = {}, {}, {}
            for n, (law, units, tenure, married, ent) in enumerate(E.values()):
                if bool(married) != w: continue
                names = []
                for i, us in enumerate(units):
                    g = [f"{n}_{i}_{j}" for j in range(len(us))]
                    for a, q in zip(g, us):
                        d = {k: {y: v} for k, v in q.items() if k not in wide}
                        if "in_HE" in d: d.update(travel_grant_clinical_placement={y: True}, travel_grant_income_assessed_support={y: True}, travel_grant_eligible_expenses={y: 2500})
                        people[a] = d
                    bus[f"{n}_{i}"] = dict(members=g, **({"is_married": {y: bool(married[i])}} if w else {})); names += g
                houses[f"{n}"] = dict(members=names, region={y: "NORTH_WEST"})
            sim = Simulation(situation=dict(people=people, benunits=bus, households=houses))
            for name, v in sim.tax_benefit_system.variables.items():
                if v.definition_period != "year": continue
                try: a = np.asarray(sim.calculate(name, y))
                except Exception as e: res[f"{name}@{y}{w}"] = "error " + type(e).__name__; continue
                res[f"{name}@{y}{w}"] = a.astype(str).tolist() if a.dtype.kind in "OSU" else np.nan_to_num(a.astype(float)).round(2).tolist()
    json.dump(res, open(out, "w"))
if __name__ == "__main__": (everything if sys.argv[2:] else main)(sys.argv[1])
