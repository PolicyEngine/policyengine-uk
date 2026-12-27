"""Households of the description, 2024/25 in the North West, on the version PYTHONPATH names."""
import json, sys
Y = 2024
def p(age, pay=0, **k): return {n: {Y: v} for n, v in dict(age=age, employment_income=pay, **k).items()}
S = lambda age, pay=0, **k: p(age, pay, in_HE=True, **k)
HOME = dict(maintenance_loan_living_arrangement="LIVING_WITH_PARENTS")
AWAY = dict(maintenance_loan_living_arrangement="AWAY_OUTSIDE_LONDON")
f, m = p(48, 30000), p(46, 20000)
E = {
"one family no pay": ([[f, m, S(19)]], None), "one family pay 8000": ([[f, m, S(19, 8000)]], None), "apart pay 8000": ([[f, m], [S(19, 8000)]], None),
"one family pay 8000 sister 10": ([[f, m, p(10), S(19, 8000)]], None),
"couple 2105": ([[p(32, 25000), S(30, 2105)]], None), "couple 15000 release": ([[p(32, 25000), S(30, 15000)]], None),
"couple 15000 release entered": ([[p(32, 25000), S(30, 15000, maintenance_loan_household_income=40000)]], None),
"council parents apart": ([[f, m], [S(19)]], "RENT_FROM_COUNCIL"), "parent 60 owner": ([[p(60, 45000)], [S(20)]], "OWNED_OUTRIGHT"),
"parent 60 entered pay 45000": ([[p(60, 45000)], [S(20, 45000, **HOME)]], None),
"student 26 one family": ([[f, m, S(26)]], None), "lone mother 20 with mother 48": ([[p(48, 45000)], [S(20, is_parent=True), p(1)]], None),
"parent on 30000 one family": ([[p(48, 30000), S(19)]], None), "partner loss": ([[p(32, 45000, trading_loss=10000), S(30)]], None),
"partner pension": ([[p(32, 30000, personal_pension_contributions=2000), S(30)]], None),
"partner deficiency": ([[p(32, 45000, dividend_income=10000, deficiency_relief=10000), S(30, 8000)]], None),
"parent studies 26000": ([[p(48, 26000, in_HE=True)], [S(20)]], None),
"self support": ([[p(60, 50000)], [S(23)]], "RENT_FROM_COUNCIL"), "self support entered": ([[p(60, 50000)], [S(23, maintenance_loan_self_supported=True)]], "RENT_FROM_COUNCIL"),
"own baby": ([[f, m, p(1), S(20)]], None), "own baby entered": ([[f, m, p(1), S(20, is_parent=True)]], None),
"partner's parents": ([[f, m], [p(23, 15000), S(22)]], None), "partner's parents entered": ([[f, m], [p(23, 15000), S(22, **AWAY)]], None),
"parent 18 older": ([[p(38, 30000), S(20, 8000)]], None), "parent 18 older entered": ([[p(38, 30000, is_parent=True), S(20, 8000)]], None),
"partner 22 older": ([[p(48, 45000), S(26)]], None), "partner 22 older entered": ([[p(48, 45000, is_claimant_or_partner=True), S(26, is_claimant_or_partner=True)]], None),
"landlord 60": ([[p(60, 45000)], [S(20)]], None), "landlord 60 entered": ([[p(60, 45000)], [S(20, rent_paid_as_lodger=6000)]], None),
"private let": ([[p(50, 45000)], [S(20)]], "RENT_PRIVATELY"), "private let pay 30000": ([[p(50, 45000)], [S(20, 30000)]], "RENT_PRIVATELY"), "private let entered": ([[p(50, 45000)], [S(20, 30000, **HOME)]], "RENT_PRIVATELY"),
"head pay 30000": ([[f, m], [S(20, 30000, is_household_head=True)]], None), "head entered": ([[f, m], [S(20, 30000, is_household_head=True, **HOME)]], None),
"brother own money": ([[f, m, S(21, savings_interest_income=8000), S(19)]], None), "brother own money entered": ([[f, m, S(21, savings_interest_income=8000), S(19, maintenance_loan_household_income=50000)]], None),
"two families": ([[p(60, 45000)], [p(36, 20000)], [S(20, 10000)]], None), "two families entered": ([[p(60, 45000)], [p(36, 20000)], [S(20, 10000, maintenance_loan_sponsor_income=45000)]], None),
"parent 52 older": ([[p(72, private_pension_income=45000)], [S(20)]], None), "alone pay 30000": ([[S(20, 30000)]], None),
"mother studies partner 45000": ([[S(20)], [p(46, 45000), S(48)]], None),
"grandparents 50000 childcare": ([[f, m, p(1, childcare_expenses=4000), S(20, is_parent=True, childcare_grant_full_time_student=True)]], None),
"grandparents 28000": ([[p(50, 28000), p(48), p(1), S(26, is_parent=True)]], None),
"student profits 6000": ([[p(32, 25000), S(30, self_employment_income=6000)]], None),
}

B = lambda age, pay=0, **k: p(age, pay, is_parent=True, **k)
SB = lambda age, pay=0, **k: S(age, pay, is_parent=True, childcare_grant_full_time_student=True, **k)
LE = dict(maintenance_loan_eligible=True)
g, h = p(66, private_pension_income=9000), p(64)
c = lambda: p(2, childcare_expenses=4000)
sf = p(33, 20000); mo = p(40, 30000)
R1 = dict(is_claimant_or_partner=True); R0 = dict(is_claimant_or_partner=False)
two = [p(50, 45000)], [p(36, 20000)]
sep = [p(60, 30000)], [p(58, 20000)]
E.update({
"N LE mother studies both LE": ([[p(45, 40000, **LE), p(20, **LE)]], None), "N same HOME": ([[p(45, 40000, **LE), p(20, **LE, **HOME)]], None), "N same HE": ([[p(45, 40000, in_HE=True), S(20)]], None),
"N LE sister LE with pay": ([[f, m, p(21, 6000, **LE), p(20, **LE, **HOME)]], None), "N LE own family no entry": ([[f, m], [p(20, **LE)]], None),
"N LE 26 one family HOME": ([[f, m, p(26, **LE, **HOME)]], None),
"N couple+child by grandparents": ([[g, h, c(), B(32, 45000), SB(30)]], None), "N same two children": ([[g, h, c(), p(5), B(32, 45000), SB(30)]], None),
"N same two children entered": ([[g, h, c(), p(5), B(32, 45000), SB(30, maintenance_loan_household_income=42740)]], None),
"N couple partner unflagged": ([[g, h, c(), p(32, 45000), SB(30)]], None),
"N couple partner unflagged entered 43870": ([[g, h, c(), p(32, 45000), SB(30, maintenance_loan_household_income=43870)]], None),
"N couple partner unflagged roles": ([[p(66, private_pension_income=9000, **R1), p(64, **R1), dict(c(), **{"is_claimant_or_partner": {Y: False}}), p(32, 45000, **R0), SB(30, **R0)]], None),
"N couple partner 5000": ([[g, h, c(), B(32, 5000), SB(30)]], None),
"N lone student mother and sister mother": ([[g, h, p(5), B(32, 45000), c(), SB(30)]], None),
"N lone student beside grandparents": ([[g, h, c(), SB(30)]], None),
"N couple grandparents 58": ([[p(58, 30000), p(56), c(), B(45, 45000), SB(30)]], None),
"N council mother 50 brother 36": ([[p(50, 45000)], [p(36, 20000)], [S(20)]], "RENT_FROM_COUNCIL"),
"N council sponsor": ([*two, [S(20, maintenance_loan_sponsor_income=45000)]], "RENT_FROM_COUNCIL"), "N council sponsor HOME": ([*two, [S(20, maintenance_loan_sponsor_income=45000, **HOME)]], "RENT_FROM_COUNCIL"),
"N council income HOME": ([*two, [S(20, maintenance_loan_household_income=45000, **HOME)]], "RENT_FROM_COUNCIL"),
"N owner income HOME": ([*two, [S(20, 10000, maintenance_loan_household_income=45000, **HOME)]], "OWNED_OUTRIGHT"), "N owner sponsor": ([*two, [S(20, maintenance_loan_sponsor_income=45000)]], "OWNED_OUTRIGHT"),
"N owner income without HOME": ([*two, [S(20, maintenance_loan_household_income=45000)]], "RENT_FROM_COUNCIL"),
"N sep none": ([*sep, [S(20)]], None), "N sep sponsor": ([*sep, [S(20, maintenance_loan_sponsor_income=50000)]], None), "N sep income HOME": ([*sep, [S(20, maintenance_loan_household_income=50000, **HOME)]], None),
"N single parent sponsor owner": ([[p(50, 45000)], [S(20, maintenance_loan_sponsor_income=30000)]], None), "N single parent sponsor council": ([[p(50, 45000)], [S(20, maintenance_loan_sponsor_income=30000)]], "RENT_FROM_COUNCIL"), "N parent 60 sponsor": ([[p(60, 45000)], [S(20, maintenance_loan_sponsor_income=30000)]], None), "N one family sponsor": ([[f, m, S(20, maintenance_loan_sponsor_income=30000)]], None), "N alone sponsor": ([[S(20, maintenance_loan_sponsor_income=45000)]], None), "N private parent sponsor": ([[p(50, 45000)], [S(20, maintenance_loan_sponsor_income=45000)]], "RENT_PRIVATELY"),
"N stepfather 33": ([[mo, sf, S(19, 8000)]], None), "N stepfather HOME": ([[mo, sf, S(19, 8000, **HOME)]], None), "N stepfather roles": ([[p(40, 30000, **R1), p(33, 20000, **R1), S(19, 8000, **R0)]], None), "N stepfather is_parent both": ([[B(40, 30000), B(33, 20000), S(19, 8000)]], None),
"N mother 60 moved in council": ([[p(60)], [S(30)]], "RENT_FROM_COUNCIL"), "N same AWAY": ([[p(60)], [S(30, **AWAY)]], "RENT_FROM_COUNCIL"), "N same mother 45000": ([[p(60, 45000)], [S(30)]], "RENT_FROM_COUNCIL"), "N same mother owner none": ([[p(60)], [S(30)]], None), "N same head": ([[p(60)], [S(30, is_household_head=True)]], "RENT_FROM_COUNCIL"),
})
E.update({
"M sister mother entry 0": ([[g, h, p(5), B(32, 45000), c(), SB(30, maintenance_loan_household_income=0)]], None),
"M couple grandparents 58 entry 43870": ([[p(58, 30000), p(56), c(), B(45, 45000), SB(30, maintenance_loan_household_income=43870)]], None),
"M couple by one grandparent 58": ([[p(58, 9000), c(), B(45, 45000), SB(30)]], None),
"M LE apart HE": ([[p(45, 40000)], [S(20)]], None),
"M two families council HOME nothing": ([*two, [S(20, **HOME)]], "RENT_FROM_COUNCIL"),
})
def partial(out):
    """is_claimant_or_partner entered for one home of two in a simulation."""
    import policyengine_uk
    from policyengine_uk import Simulation
    res = {}
    for name, all_ in (("N P partial roles", False), ("N P roles for all", True), ("N P no roles", None)):
        people, bu, hh = {}, {}, {}
        for i in range(2):
            ms = [dict(f), dict(m), S(19)]
            if all_ or (all_ is False and i == 0):
                for q, r in zip(ms, (True, True, False)): q["is_claimant_or_partner"] = {Y: r}
            people.update({f"{i}{j}": q for j, q in enumerate(ms)})
            names = [f"{i}{j}" for j in range(3)]; bu[f"b{i}"] = dict(members=names); hh[f"h{i}"] = dict(members=names, region={Y: "NORTH_WEST"})
        sim = Simulation(situation=dict(people=people, benunits=bu, households=hh))
        res[name] = [float(x) for v in ("maintenance_loan_household_income", "maintenance_loan") for x in sim.calculate(v, Y)[[2, 5]]]
    for name, all_ in (("M couples partial roles", False), ("M couples roles for all", True), ("M couples no roles", None)):
        people, bu, hh = {}, {}, {}
        for i in range(2):
            ms = [p(32, 45000), S(30)]
            for q in ms:
                if all_ or (all_ is False and i == 0): q["is_claimant_or_partner"] = {Y: True}
            names = [f"{i}{j}" for j in range(2)]; people.update(zip(names, ms)); bu[f"b{i}"] = dict(members=names); hh[f"h{i}"] = dict(members=names, region={Y: "NORTH_WEST"})
        sim = Simulation(situation=dict(people=people, benunits=bu, households=hh))
        res[name] = [float(x) for v in ("maintenance_loan_household_income", "maintenance_loan") for x in sim.calculate(v, Y)[[1, 3]]]
    return res
def main(out):
    import policyengine_uk
    from policyengine_uk import Simulation
    res = {}
    for name, (units, tenure) in E.items():
        if "/main/" in policyengine_uk.__file__: units = [[{k: v for k, v in q.items() if k != "maintenance_loan_self_supported"} for q in u] for u in units]
        people = {f"{i}{j}": q for i, u in enumerate(units) for j, q in enumerate(u)}
        sim = Simulation(situation=dict(people=people, benunits={f"b{i}": dict(members=[f"{i}{j}" for j in range(len(u))], would_claim_uc={Y: False}, would_claim_tfc={Y: False}) for i, u in enumerate(units)}, households=dict(h=dict(members=list(people), region={Y: "NORTH_WEST"}, **({"tenure_type": {Y: tenure}} if tenure else {})))))
        res[name] = [round(float(sim.calculate(v, Y)[-1])) for v in ("maintenance_loan_household_income", "maintenance_loan", "parents_learning_allowance", "childcare_grant")] + [round(float(sim.calculate("household_net_income", Y)[0]), 2)]
    res.update(partial(out))
    json.dump(dict(where=policyengine_uk.__file__, res=res), open(out, "w"))
def everything(out):
    """Every yearly variable for a few homes, to list those that move."""
    import numpy as np
    from policyengine_uk import Simulation
    res = {}
    for y in (2016, 2024, 2029):
        people, units, houses = {}, {}, {}
        for n, (us, tenure) in enumerate(E.values()):
            names = []
            for i, u in enumerate(us):
                g = []
                for j, q in enumerate(u):
                    d = {k: {y: v[Y]} for k, v in q.items() if k not in ("maintenance_loan_living_arrangement", "maintenance_loan_household_income", "maintenance_loan_sponsor_income", "maintenance_loan_self_supported", "is_claimant_or_partner")}
                    if "in_HE" in d: d.update(travel_grant_clinical_placement={y: True}, travel_grant_income_assessed_support={y: True}, travel_grant_eligible_expenses={y: 2500})
                    people[f"{n}_{i}_{j}"] = d; g.append(f"{n}_{i}_{j}")
                units[f"{n}_{i}"] = dict(members=g); names += g
            houses[f"{n}"] = dict(members=names, region={y: "NORTH_WEST"})
        sim = Simulation(situation=dict(people=people, benunits=units, households=houses))
        for name, v in sim.tax_benefit_system.variables.items():
            if v.definition_period != "year": continue
            try: a = np.asarray(sim.calculate(name, y))
            except Exception as e: res[f"{name}@{y}"] = "error " + type(e).__name__; continue
            res[f"{name}@{y}"] = a.astype(str).tolist() if a.dtype.kind in "OSU" else np.nan_to_num(a.astype(float)).round(2).tolist()
    json.dump(res, open(out, "w"))
if __name__ == "__main__": (main if sys.argv[1] == "examples" else everything)(sys.argv[2])
