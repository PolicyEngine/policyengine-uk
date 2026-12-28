import pytest

from policyengine_uk import Simulation

Y = 2026
E, C, G = "is_entitled_to_guardians_allowance", "guardians_allowance_full_rate_child_weeks", "guardians_allowance"


def run(people, unit=None, home=None, year=Y, other=None, names=()):
    names_ = list(people)
    s = {"people": people, "benunits": {"b": {"members": [n for n in names_ if n not in (other or [])], **(unit or {})}}, "households": {"h": {"members": names_, "council_tax": {Y: 0}, **(home or {})}}}
    if other:
        s["benunits"]["o"] = {"members": other, "would_claim_uc": {Y: False}}
    sim = Simulation(situation=s)
    return {(v, y): [round(float(x), 2) for x in sim.calculate(v, y)] for v, y in names}


def test_probe():
    L = []
    both = [(G, 2026), (G, 2027), (E, 2027), (C, 2027)]
    kid = {"age": {Y: 5}}
    for label, facts in {
        "2026 only": {E: {2026: True}, C: {2026: 52}},
        "ended in 2027": {E: {2026: True, 2027: False}, C: {2026: 52, 2027: 0}},
        "26 weeks in 2026": {E: {2026: True}, C: {2026: 26}},
        "26 then 52": {E: {2026: True}, C: {2026: 26, 2027: 52}},
        "payment entered in 2026": {E: {2026: True}, G: {2026: 500}},
    }.items():
        L.append(f"{label}: {run({'a': {'age': {Y: 40}, **facts}, 'k': kid}, names=both)}")
    cap = [("universal_credit", Y), (G, Y), ("household_net_income", Y)]
    home = {"region": {Y: "NORTH_WEST"}, "tenure_type": {Y: "RENT_FROM_COUNCIL"}, "rent": {Y: 12_000}}
    unit = {"would_claim_uc": {Y: True}, "would_claim_child_benefit": {Y: True}}
    for label, facts in {
        "cap, none": {},
        "cap, 4 weeks": {E: {Y: True}, C: {Y: 4}},
        "cap, 4 weeks as cash": {E: {Y: False}, G: {Y: 91.80}},
    }.items():
        rest = {G: {Y: 0}} if G in facts else {}
        people = {"a": {"age": {Y: 40}, **facts}, "p": {"age": {Y: 38}, **rest}, "k": {**kid, **rest}, "l": {"age": {Y: 4}, **rest}}
        L.append(f"{label}: {run(people, unit, home, names=cap)}")
        if "as cash" in label:
            L.append(f"cap, with the award: {run(people, {**unit, 'universal_credit': {Y: 20268.42}}, home, names=cap)}")
    two = {"a": {"age": {Y: 40}, E: {Y: True}, G: {Y: 500}}, "k": kid, "x": {"age": {Y: 40}, E: {Y: True}, C: {Y: 52}}, "z": kid}
    L.append(f"one family's cash only: {run(two, other=['x', 'z'], names=[(G, Y)])}")
    two["x"][G] = {Y: 1193.40}
    L.append(f"both: {run(two, other=['x', 'z'], names=[(G, Y)])}")
    hb = [("housing_benefit", Y), ("housing_benefit_non_dep_deductions", Y), (G, Y), ("household_net_income", Y)]
    for label, facts in {"lodger, none": {}, "lodger, 52 weeks": {E: {Y: True}, C: {Y: 52}}, "lodger, 22 weeks": {E: {Y: True}, C: {Y: 22}}, "lodger, 22 weeks, deduction entered": {E: {Y: True}, C: {Y: 22}, "household_benefits_individual_non_dep_deduction": {Y: 2821.20}}}.items():
        people = {"c": {"age": {Y: 75}, "state_pension": {Y: 9_000}, "housing_benefit_reported": {Y: 1}, "is_household_head": {Y: True}}, "n": {"age": {Y: 40}, "employment_income": {Y: 14_040}, "hours_worked": {Y: 1_820}, **facts}}
        if "entered" in label:
            people["c"]["household_benefits_individual_non_dep_deduction"] = {Y: 0}
        L.append(f"{label}: {run(people, {'would_claim_pc': {Y: True}, 'would_claim_uc': {Y: False}}, {**home, 'rent': {Y: 8_000}}, other=['n'], names=hb)}")
    pytest.fail("\n".join(x[:390] for x in L), pytrace=False)
