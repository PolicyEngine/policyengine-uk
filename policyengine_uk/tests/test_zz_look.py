import pytest
from policyengine_uk import Simulation

Y = 2026


def sim(*families, savings=0, one_home=False):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (ages, family, rent, *own) in enumerate(families):
        own = own or [{}] * len(ages)
        names = [f"p{i}_{k}" for k in range(len(ages))]
        for n, a, o in zip(names, ages, own):
            s["people"][n] = {"age": {Y: a}, **{k: {Y: v} for k, v in o.items()}}
        s["benunits"][f"b{i}"] = {"members": names, **{k: {Y: v} for k, v in family.items()}}
        if one_home and i:
            s["households"]["h0"]["members"] += names
        else:
            s["households"][f"h{i}"] = {"members": list(names), "region": {Y: "NORTH_EAST"}, "tenure_type": {Y: "RENT_FROM_COUNCIL"}, "rent": {Y: rent}, "savings": {Y: savings}}
    return Simulation(situation=s)


def test_look():
    out = ["LOOK"]

    def show(label, s, names=("universal_credit",)):
        out.append(label + ": " + "; ".join(n + " " + ",".join(f"{x:.2f}" for x in s.calculate(n, Y).astype(float)) for n in ("is_claimant_or_partner", *names)))

    M, C, R, S = {"is_married": True}, {"is_couple": True}, {"relation_type": "COUPLE"}, {"relation_type": "SINGLE"}
    names = ("pension_credit", "housing_benefit", "council_tax_reduction", "universal_credit")
    for label, entry in (("none", {}), ("is_couple", C), ("relation", R), ("married", M)):
        show("80+75 beside " + label, sim(((80, 75), {}, 6_000), ((50, 31), entry, 6_000)), names)
    pytest.fail("\n".join(out), pytrace=False)
