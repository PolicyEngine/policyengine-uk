import pytest
from policyengine_uk import Simulation

UC, COL = "universal_credit", "cost_of_living_means_tested_payment"
SU = "uc_is_in_startup_period"
TSU = "tax_free_childcare_self_employment_start_up_period"
ABS = "tax_free_childcare_qualifying_temporary_absence"
CL = "tax_free_childcare_on_carers_leave"
PREG = "uc_is_in_pregnancy_or_post_confinement_period"
FOS = "uc_is_responsible_foster_parent_of_child_under_one"
ADO = "uc_is_adopter_in_first_year"
OUT = []


def trader(y, profit=4000, age=35, **more):
    return {"age": {y: age}, "self_employment_income": {y: profit}, "hours_worked": {y: 1900},
            "employment_status": {y: "FT_SELF_EMPLOYED"}, **more}


def homes(y, units, regions, unit=None, home=None, reform=None):
    """units: name -> dict of people"""
    s = {"people": {}, "benunits": {}, "households": {}}
    for (n, ps), r in zip(units.items(), regions):
        m = []
        for p, f in ps.items():
            s["people"][n + p] = f
            m.append(n + p)
        s["benunits"][n] = {"members": m, "would_claim_uc": {y: True}, **(unit or {}).get(n, {})}
        s["households"][n] = {"members": m, "region": {y: r}, **(home or {}).get(n, {})}
    return Simulation(situation=s, reform=reform)


def row(sim, var, years):
    return " | ".join(f"{y}:" + ",".join(f"{v:.2f}" for v in sim.calculate(var, y)) for y in years)


def add(tag, f):
    try:
        OUT.append(f"{tag} {f()}"[:380])
    except Exception as e:
        OUT.append(f"{tag} ERROR {type(e).__name__}: {e}"[:380])


N4 = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def test_table():
    for y in (2019, 2020):
        for fact in (SU, ADO, FOS, PREG):
            s = homes(y, {f"h{i}": {"a": trader(y, **{fact: {y: True}})} for i in range(4)}, N4)
            add(f"A {fact[:22]} entered {y} UC", lambda: row(s, UC, range(y, y + 4)))
    s = homes(2019, {f"h{i}": {"a": trader(2019)} for i in range(4)}, N4)
    add("A none UC", lambda: row(s, UC, range(2019, 2023)))
    s = homes(2019, {f"h{i}": {"a": trader(2019, **{SU: {2019: True, 2020: True}})} for i in range(4)}, N4)
    add("A startup 2019+2020 UC", lambda: row(s, UC, range(2019, 2023)))
    # a two-year entry beside another home's October entry
    for other in ("2027-10", "2027", "2026-10", "year:2027:2"):
        s = homes(2026, {"one": {"a": trader(2026, **{SU: {"year:2026:2": True}})},
                         "two": {"a": trader(2026, **{SU: {other: True}})}}, ["LONDON"] * 2)
        add(f"B first year:2026:2, other {other} UC", lambda: row(s, UC, range(2026, 2030)))
    s = homes(2026, {"one": {"a": trader(2026, **{SU: {"year:2026:2": True}})}, "two": {"a": trader(2026)}}, ["LONDON"] * 2)
    add("B first year:2026:2, other none UC", lambda: row(s, UC, range(2026, 2030)))
    s = homes(2026, {"one": {"a": trader(2026, **{SU: {"2026-05": True}})}, "two": {"a": trader(2026, **{SU: {"2026-10": True}})}}, ["LONDON"] * 2)
    add("B May beside October UC", lambda: row(s, UC, range(2026, 2029)))
    s = homes(2026, {"one": {"a": trader(2026, **{SU: {2026: True, 2027: True}})}, "two": {"a": trader(2026, **{SU: {2026: True}})}, "three": {"a": trader(2026, **{SU: {2027: True}})}}, ["LONDON"] * 3)
    add("B annual 26+27 / 26 / 27 UC", lambda: row(s, UC, range(2026, 2029)))
    for extra in ({}, {"self_employment_income": {2026: 4000, 2027: 4000}}):
        s = homes(2026, {"one": {"a": {**trader(2026, **{SU: {2026: True}}), **extra}}}, ["LONDON"])
        add(f"C example {'held' if extra else 'uprated'} UC", lambda: row(s, UC, (2026, 2027)))
    # lone parents, no UC claim
    for kids in (1, 2):
        for fact in (TSU, ABS, CL):
            for r in ("LONDON", "WALES"):
                ch = {f"k{k}": {"age": {2027: 2}, "childcare_expenses": {2027: 5000 if kids == 1 else 10000}} for k in range(kids)}
                s = homes(2026, {"one": {"a": {**trader(2026, **{fact: {2026: True}}), **({"self_employment_income": {2026: 4000, 2027: 4000}})}, **ch}}, [r],
                          unit={"one": {"would_claim_uc": {2026: False}, "would_claim_tfc": {2026: True}, "would_claim_extended_childcare": {2026: True}}})
                add(f"D {fact[19:40]} kids {kids} {r} TFC;hours;net", lambda: " ; ".join(f"{float(s.calculate(v, 2027).sum()):.2f}" for v in ("tax_free_childcare", "extended_childcare_entitlement", "household_net_income")))
    # Scottish parent of the description
    s = Simulation(situation={"people": {"p": {**trader(2026, 1, **{SU: {2026: True}}), "private_pension_income": {2027: 12000}}, "c": {"age": {2027: 12}, "employment_income": {2027: 500}}, "o": {"age": {2027: 23}}},
        "benunits": {"f": {"members": ["p", "c"], "benunit_reported_capital": {2027: 16000}, "would_claim_uc": {2026: True}}, "s": {"members": ["o"]}},
        "households": {"h": {"members": ["p", "c", "o"], "region": {2026: "SCOTLAND"}, "rent": {2026: 6000}}}})
    add("E Scottish UC", lambda: row(s, UC, (2026, 2027)))
    add("E Scottish SCP", lambda: row(s, "scottish_child_payment", (2026, 2027)))
    # Carer's leave beside a partner at the limit, by nation and year
    for y in (2023, 2024, 2026):
        us = {}
        for i in range(4):
            us[f"h{i}"] = {"a": {"age": {y: 35}, "employment_income": {y: 0}, CL: {y: True}}, "b": {"age": {y: 35}, "employment_income": {y: 100000}, "hours_worked": {y: 1900}, "employment_status": {y: "FT_EMPLOYED"}}, "c": {"age": {y: 2}, "childcare_expenses": {y: 10000, y + 1: 10000}}}
        s = homes(y, us, N4, unit={f"h{i}": {"would_claim_tfc": {y: True}} for i in range(4)})
        add(f"F carer's leave {y} TFC", lambda: " | ".join(f"{q}:" + ",".join(f"{v:.0f}" for v in s.calculate("tax_free_childcare", q, map_to='benunit')) for q in (y, y + 1)))
    # Cost of Living Payment
    w = lambda a, b: {"employment_income": {2022: a, 2023: b}}
    base = {"age": {2022: 35}}
    us = {
        "ended trader": {"a": trader(2022, **{SU: {2022: True}})},
        "both years": {"a": trader(2022)},
        "job lost": {"a": {**base, **w(40000, 0), PREG: {2022: True}}},
        "job found": {"a": {**base, **w(0, 40000), PREG: {2022: True}}},
        "job found, no fact": {"a": {**base, **w(0, 40000)}},
        "job lost, no fact": {"a": {**base, **w(40000, 0)}},
        "pensioner": {"a": {"age": {2022: 75}, "state_pension_reported": {2022: 5000}}, "b": {"age": {2022: 74}, ABS: {2022: True}}},
        "couple, partner's fact": {"a": trader(2022, **{ADO: {2022: True}}), "b": trader(2022)},
    }
    s = homes(2022, us, ["LONDON"] * len(us))
    add("G " + "/".join(us), lambda: row(s, COL, (2022, 2023)))
    add("G UC", lambda: row(s, UC, (2022, 2023)))
    for r in N4[1:]:
        s = homes(2022, us, [r] * len(us))
        add("G " + r, lambda: row(s, COL, (2022, 2023)))
    path = "gov.treasury.cost_of_living_support.means_tested_households.amount"
    for amt in (0, 100, 300, 301, 302, 1800):
        s = homes(2022, us, ["LONDON"] * len(us), reform={path: {"2023": amt}})
        add(f"G amount {amt}", lambda: row(s, COL, (2023,)))
        add(f"G amount {amt} baseline", lambda: row(s.baseline, COL, (2023,)))
    # tax credits in both years, with an ended fact
    us = {"tc": {"a": {"age": {2022: 35}, "employment_income": {2022: 12000}, "hours_worked": {2022: 1900}, ABS: {2022: True}}, "c": {"age": {2022: 5}}},
          "tc none": {"a": {"age": {2022: 35}, "employment_income": {2022: 12000}, "hours_worked": {2022: 1900}}, "c": {"age": {2022: 5}}}}
    s = homes(2022, us, ["LONDON"] * 2, unit={n: {"would_claim_uc": {2022: False}, "working_tax_credit_reported": {2022: 1000}} for n in ()})
    add("H one child, wages 12000 COL", lambda: row(s, COL, (2022, 2023)))
    s = homes(2021, {"t": {"a": trader(2021, **{SU: {2021: True}})}, "u": {"a": trader(2021)}}, ["LONDON"] * 2)
    add("I entered 2021 COL", lambda: row(s, COL, (2021, 2022, 2023)))
    # marginal rates and a reform branch the year after
    s = homes(2026, {"one": {"a": trader(2026, 16000, **{SU: {2026: True}})}, "two": {"a": trader(2026, 16000)}}, ["LONDON"] * 2, home={n: {"rent": {2026: 9600}} for n in ("one", "two")})
    add("J marginal tax rate (one had the fact in 2026, two never)", lambda: row(s, "marginal_tax_rate", (2026, 2027)))
    add("J UC", lambda: row(s, UC, (2026, 2027)))
    pytest.fail("\n".join(OUT), pytrace=False)
