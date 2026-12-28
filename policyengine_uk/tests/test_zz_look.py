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
    show("80+75 beside is_couple", sim(((80, 75), {}, 0), ((50, 31), C, 0)), ("pension_credit",))
    show("80+75 alone", sim(((80, 75), {}, 0)), ("pension_credit",))
    show("50+31 single entered, rent 15000", sim(((50, 31), S, 15_000)))
    show("50+29 single entered, rent 15000", sim(((50, 29), S, 15_000)))
    show("50 alone entered couple, rent 15000", sim(((50,), R, 15_000)))
    show("35+17+5 married", sim(((35, 17, 5), M, 6_000)))
    show("35+17+5 couple", sim(((35, 17, 5), R, 6_000)))
    show("40+17 couple", sim(((40, 17), R, 6_000)), ("universal_credit", "child_benefit"))
    show("shared home 18000", sim(((50, 29), M, 0), ((33,), {}, 0), savings=18_000, one_home=True), ("universal_credit",))
    rich, poor = {"employment_income": 90_000}, {}
    show("tie rich first", sim(((50, 29, 29), M, 6_000, {}, rich, poor)))
    show("tie rich second", sim(((50, 29, 29), M, 6_000, {}, poor, rich)))
    show("50+29+5 partner 90000", sim(((50, 29, 5), M, 6_000, {"employment_income": 20_000}, rich, {})))
    show("50+29 rent 6000", sim(((50, 29), M, 6_000)))
    show("three homes", sim(((50, 29), M, 15_000), ((50, 31), {}, 15_000), ((50, 29), C, 15_000)))
    show("90+69 pension 5200 beside couple", sim(((90, 69), M, 0, {}, {"state_pension": 5_200}), ((50, 31), C, 0)), ("pension_credit",))
    pytest.fail("\n".join(out), pytrace=False)
