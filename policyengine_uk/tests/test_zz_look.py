"""Throwaway look at single homes, not for merging."""

import numpy as np
import pytest

from policyengine_uk import Simulation

S, NC, M, C, R = (
    {"relation_type": "SINGLE"},
    {"is_couple": False},
    {"is_married": True},
    {"is_couple": True},
    {"relation_type": "COUPLE"},
)


def role(*flags):
    return [{"is_claimant_or_partner": bool(f)} for f in flags]


def sit(year, *homes, rent=15_000, region="NORTH_EAST", extra=None, home={}):
    """Homes: a list of families (ages, entry, inputs for each person)."""
    r = {"people": {}, "benunits": {}, "households": {}}
    for i, families in enumerate(homes):
        everyone = []
        for j, (ages, entry, *own) in enumerate(families):
            names = [f"p{i}_{j}_{k}" for k in range(len(ages))]
            for n, a, o in zip(names, ages, own or [{}] * len(ages)):
                r["people"][n] = {"age": {year: a}} | {
                    k: {year: v} for k, v in o.items()
                }
            r["benunits"][f"b{i}_{j}"] = {"members": names} | {
                k: v if isinstance(v, dict) else {year: v} for k, v in entry.items()
            }
            everyone += names
        r["households"][f"h{i}"] = {
            "members": everyone,
            "region": {year: region},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "rent": {year: rent},
        } | {k: {year: v} for k, v in home.items()}
    return r | (extra or {})


NAMES = [
    "is_claimant_or_partner",
    "universal_credit",
    "pension_credit",
    "housing_benefit",
    "household_net_income",
]


def values(sim, year, names=NAMES):
    out = []
    for n in names:
        v = np.asarray(sim.calculate(n, year))
        out.append("/".join(f"{float(x):.2f}".removesuffix(".00") for x in v))
    return " | ".join(out)


def run(year, *homes, names=NAMES, **kwargs):
    return lambda: values(Simulation(situation=sit(year, *homes, **kwargs)), year, names)


OTHERS = [[((50, 48), {})], [((40,), {})]]
OTHERS_ROLES = [[((50, 48), {}, *role(1, 1))], [((40,), {}, *role(1))]]
RICH, POOR = {"employment_income": 90_000}, {}


def tie(first, second, roles=None):
    own = [{}, first, second]
    if roles:
        own = [o | {"is_claimant_or_partner": f} for o, f in zip(own, roles)]
    return [((50, 29, 29), M, *own)]


def axes(entry):
    def f():
        e = {"axes": [[{"name": "employment_income", "count": 3, "min": 0, "max": 9000, "period": 2026}]]}
        return values(Simulation(situation=sit(2026, [((50, 31), entry)], [((50, 31), {})], [((50, 29), C)], extra=e)), 2026)
    return f


def later_set(value):
    def f():
        sim = Simulation(situation=sit(2026, [((50, 31), {})], [((50, 31), R)], [((50, 29), M)]))
        before = values(sim, 2026, ["universal_credit"])
        sim.set_input("is_couple", 2026, np.array(value))
        return before + " || " + values(sim, 2026, ["universal_credit"])
    return f


def copies():
    sim = Simulation(situation=sit(2026, [((50, 31), S)], [((50, 31), {})], [((50, 29), M)]))
    one = values(sim, 2026)
    return f"{one == values(sim.clone(), 2026) == values(sim.get_branch('x'), 2026)} {one}"


def rebuilt():
    sim = Simulation(situation=sit(2026, [((50, 31), S)], [((50, 31), {})], [((50, 29), M)]))
    return values(Simulation(dataset=sim.dataset), 2026)


def reform():
    return values(
        Simulation(
            situation=sit(2026, [((50, 31), S)], [((50, 31), {})], [((50, 29), M)]),
            reform={"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2026": 15_000}},
        ),
        2026,
    )


def two_years():
    s = sit(2025, [((50, 31), {"relation_type": {2025: "SINGLE", 2026: "SINGLE"}})], [((50, 31), {"is_couple": {2025: False}})], [((50, 31), {})])
    for p in s["people"].values():
        p["age"][2026] = p["age"][2025]
    for h in s["households"].values():
        for k in ("region", "tenure_type", "rent"):
            h[k][2026] = h[k][2025]
    sim = Simulation(situation=s)
    return values(sim, 2025, ["universal_credit"]) + " || " + values(sim, 2026, ["universal_credit"])


def odd(p):
    return run(2026, [((50, 31), {"is_couple": {p: False}})], [((50, 31), {})], [((50, 31), {"relation_type": {p: "SINGLE"}})], names=["universal_credit"])


def two_units(year, a, b, entries=({}, {}), **kwargs):
    return run(year, [((a,), entries[0]), ((b,), entries[1])], **kwargs)


SP, PAY = {"state_pension": 5_200}, {"employment_income": 7_200}
KEEP = {"has_mixed_age_couple_pension_credit_saving": True}
P29 = [((50, 31), S, {"employment_income": 6_000}, {"employment_income": 6_000})]
CASES = {
    "mixed saving": run(2026, [((70, 45), M | KEEP)], rent=6_000),
    "mixed saving pay": run(2026, [((70, 45), M | KEEP, SP, PAY)], rent=6_000),
    "mixed R pay": run(2026, [((70, 45), R, SP, PAY)], rent=6_000),
    "mixed R no income": run(2026, [((70, 45), R)], rent=6_000),
    "both 6000 rent 30000": run(2026, P29, rent=30_000),
    "both 6000 rent 30000 two units": run(2026, [((50,), {}, {"employment_income": 6_000}), ((31,), {}, {"employment_income": 6_000})], rent=30_000),
    "75 72 SP 5200 S": run(2026, [((75, 72), S, {}, SP)], rent=6_000),
    "75 72 SP 5200 n": run(2026, [((75, 72), NC, {}, SP)], rent=6_000),
    "75 72 SP 5200 two units": run(2026, [((75,), {}), ((72,), {}, SP)], rent=6_000),
    "child S": run(2026, [((50, 31, 10), S)]),
    "child two units": run(2026, [((50, 10), {}), ((31,), {})]),
    "tie roles others left out": run(2026, tie(RICH, POOR, (1, 0, 1)), *OTHERS, rent=6_000),
}


@pytest.mark.parametrize("part", range(4))
def test_look(part):
    lines = []
    for name in list(CASES)[part::4]:
        try:
            text = CASES[name]()
        except Exception as error:
            text = f"STOPS {type(error).__name__}: {str(error)[:80]}"
        lines.append(f"@@ {name}: {text}")
    pytest.fail("\n" + "\n".join(lines), pytrace=False)
