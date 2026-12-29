import pytest
from policyengine_uk import Simulation

SMP = "statutory_maternity_pay"
OUT = []


def run(name, people, together=True):
    s = {"people": {}, "benunits": {}, "households": {}}
    for k, p in people.items():
        s["people"][k] = {"age": {y: 30 + y - 2024 for y in (2024, 2025, 2026)}, **p}
        s["benunits"]["b" + k] = {"members": [k]}
        s["households"]["h" + k] = {"members": [k], "region": {y: "LONDON" for y in (2024, 2025, 2026)}}
    try:
        v = Simulation(situation=s).calculate(SMP + "_received", 2026)
        OUT.append(f"MEASURED|{name}|{[round(float(x), 2) for x in v]}")
    except Exception as e:
        OUT.append(f"MEASURED|{name}|{type(e).__name__} {str(e)[:120]}")


def facts(cash, **more):
    return {
        SMP: cash,
        SMP + "_later_weeks": {2026: 10},
        SMP + "_average_weekly_earnings": {2026: 500},
        SMP + "_continuous_employment": {2026: True},
        SMP + "_qualifying_year": {2026: 2026},
        **more,
    }


def test_probe():
    a, b = facts({2025: 5000}), {SMP: {2026: 7000}}
    run("a alone (0 expected)", {"a": a})
    run("a with neighbour 2026", {"a": a, "b": b})
    run("neighbour first", {"b": b, "a": a})
    c, d = facts({2024: 5000}), {SMP: {2025: 6000}}
    run("cash 2024 alone", {"a": c})
    run("cash 2024 with neighbour 2025", {"a": c, "b": d})
    run("own zero for 2026", {"a": facts({2025: 5000, 2026: 0})})
    both = facts({2025: 5000}, **{SMP + "_earnings_related_weeks": {2026: 0}})
    run("complete facts (1943.20)", {"a": both})
    run("complete with neighbour", {"a": both, "b": b})
    run("span, alone", {"a": {SMP: {"year:2025:2": 5000}}})
    run("span with neighbour 2026", {"a": {SMP: {"year:2025:2": 5000}}, "b": b})
    pytest.fail("\n".join(OUT))
