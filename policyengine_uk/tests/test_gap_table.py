from policyengine_uk import Simulation

Y = 2026
OUT = ["universal_credit", "uc_standard_allowance", "pension_credit", "council_tax_benefit", "child_benefit_hitc", "marriage_allowance", "household_net_income"]


def run(ages, entry, person, unit=None, child=None, y=Y):
    people = {f"p{i}": {"age": {y: a}, **{k: {y: v} for k, v in q.items()}} for i, (a, q) in enumerate(zip(ages, person))}
    if child is not None:
        people["c"] = {"age": {y: child}}
    n = list(people)
    s = Simulation(situation={"people": people, "benunits": {"b": {"members": n, **{k: {y: v} for k, v in {**entry, **(unit or {})}.items()}}}, "households": {"h": {"members": n, "region": {y: "NORTH_EAST"}, "council_tax": {y: 1500}, "rent": {y: 6000}, "tenure_type": {y: "RENT_FROM_COUNCIL"}}}})
    return [round(float(s.calculate(v, y).sum()), 2) for v in OUT]


def test_table():
    rows = []
    for label, ages, person, child in [
        ("no income", (50, 29), ({}, {}), None),
        ("younger earns 15000", (50, 29), ({}, {"employment_income": 15000}), None),
        ("elder earns 15000", (50, 29), ({"employment_income": 15000}, {}), None),
        ("younger earns 90000, child 5", (50, 29), ({"employment_income": 20000}, {"employment_income": 90000}), 5),
        ("pensioners 90 and 69", (90, 69), ({"state_pension_reported": 9000}, {"state_pension_reported": 3000}), None),
        ("gap 19, no income", (50, 31), ({}, {}), None),
    ]:
        for name, entry in [("no entry", {}), ("is_married", {"is_married": True}), ("is_couple", {"is_couple": True}), ("relation_type", {"relation_type": "COUPLE"})]:
            rows.append((label, name, run(ages, entry, person, child=child)))
    raise AssertionError("\n" + str(OUT) + "\n" + "\n".join(map(str, rows)))
