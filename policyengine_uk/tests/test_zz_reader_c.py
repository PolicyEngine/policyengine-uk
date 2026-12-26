import pytest
from policyengine_uk import Simulation

FLAG = "is_before_first_september_following_16th_birthday"
F = "is_looked_after_by_local_authority"
OUT = ["uc_childcare_element", "universal_credit", "scottish_child_payment", "tax_free_childcare",
       "council_tax_reduction_working_age_childcare_deduction", "council_tax_reduction", "household_net_income"]


def run(fams, year=2025, region="LONDON"):
    """fams: list of families (list of people) one household each, all in one simulation"""
    P, B, HH = {}, {}, {}
    for i, fam in enumerate(fams):
        names = []
        for j, facts in enumerate(fam):
            n = f"p{i}_{j}"
            P[n] = {k: {year: v} for k, v in facts.items()}
            names.append(n)
        B[f"b{i}"] = {"members": names, "would_claim_uc": {year: True}}
        HH[f"h{i}"] = {"members": names, "region": {year: region}, "council_tax": {year: 2000}}
    s = Simulation(situation={"people": P, "benunits": B, "households": HH})
    rows = []
    for v in OUT:
        x = s.calculate(v, year)
        ent = s.tax_benefit_system.get_variable(v).entity.key
        if ent == "person":
            x = s.populations["benunit"].sum(x)
        rows.append([float(a) for a in x])
    return list(zip(*rows))


def par(earn=12000, age=35, **k):
    return {"age": age, "employment_income": earn, "weekly_hours": 35, **k}


def test_table():
    t = []

    def add(label, fams, names=None, **k):
        try:
            for i, r in enumerate(run(fams, **k)):
                t.append(f"{label} [{(names or range(9))[i]}] " + " ".join(f"{a:.2f}" for a in r))
        except Exception as e:
            t.append(f"{label} ERROR {type(e).__name__} {str(e)[:200]}")

    kid = {"age": 3, "childcare_expenses": 6000}
    own = {"age": 6}
    t.append("elem uc scp tfc ctrded ctr net")
    add("A own3", [[par(), dict(kid)]])
    add("B foster3+own6", [[par(), own, {**kid, F: True}]])
    add("C foster3 only", [[par(), {**kid, F: True}]])
    # one family's September flag beside an unrelated family with a child of 3
    teen = {"age": 17, "childcare_expenses": 0}
    add("D flag True on teen only, same family", [[par(), dict(kid), {**teen, FLAG: True}]])
    add("D0 no flag", [[par(), dict(kid), teen]])
    add("E flag False on 16yo in family 1; family 2 has child 3", [[par(), {"age": 16, FLAG: False}], [par(), dict(kid)]], ["f1", "f2"])
    add("E0 no flag", [[par(), {"age": 16}], [par(), dict(kid)]], ["f1", "f2"])
    add("F dob on teen only; f2 child 3", [[par(), {"age": 17, "date_of_birth": 20080901}], [par(), dict(kid)]], ["f1", "f2"])
    add("G flag parent-cost", [[par(childcare_expenses=6000), {"age": 3}, {**teen, FLAG: True}]])
    add("H couple55/30 cost on younger", [[par(age=55), {"age": 30, "employment_income": 12000, "childcare_expenses": 6000}, {"age": 3}]])
    add("H2 couple55/30 cost on child", [[par(age=55), {"age": 30, "employment_income": 12000}, dict(kid)]])
    add("I couple40/38 cost on younger", [[par(age=40), {"age": 38, "employment_income": 12000, "childcare_expenses": 6000}, {"age": 3}]])
    add("J teen parent 17 in grandparent unit", [[par(age=40, childcare_expenses=0), {"age": 17}, {"age": 0, "childcare_expenses": 6000}]])
    add("K 16yo cost", [[par(), own, {"age": 16, "childcare_expenses": 6000}]])
    add("K2 16yo NOT in education", [[par(), own, {"age": 16, "childcare_expenses": 6000, "current_education": "NOT_IN_EDUCATION"}]])
    add("L 17yo default", [[par(), own, {"age": 17, "childcare_expenses": 6000}]])
    add("L2 17yo dob 0831", [[par(), own, {"age": 17, "childcare_expenses": 6000, "date_of_birth": 20080831}]])
    add("L3 17yo dob 0901", [[par(), own, {"age": 17, "childcare_expenses": 6000, "date_of_birth": 20080901}]])
    add("M third child under limit", [[par(), {"age": 5}, {"age": 4}, {"age": 2, "childcare_expenses": 6000}]])
    add("N adopt", [[par(), {**kid, "is_placed_for_adoption": True}]])
    add("O foster18", [[par(), own, {"age": 18, F: True, "childcare_expenses": 6000}]])
    for earn in (12000, 25000, 43000):
        for lab, k in (("own only 2000", []), ("17yo 30000", [{"age": 17, "childcare_expenses": 30000}]),
                       ("17yo 6000", [{"age": 17, "childcare_expenses": 6000}]),
                       ("foster3 6000", [{**kid, F: True}]), ("foster3 0", [{"age": 3, F: True}]),
                       ("17yo 0", [{"age": 17}])):
            add(f"S {earn} {lab}", [[par(earn), {"age": 6, "childcare_expenses": 2000}, *k]], region="SCOTLAND")
            if earn != 12000:
                add(f"W {earn} {lab}", [[par(earn), {"age": 6, "childcare_expenses": 2000}, *k]], region="WALES")
    # families with no UC claim at all in Scotland: same non-UC deduction on main?
    pytest.fail("\n".join(["TABLE"] + t))
