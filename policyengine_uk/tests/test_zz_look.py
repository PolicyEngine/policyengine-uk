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
CASES = {
    "single S": run(2026, [((50, 31), S)]),
    "single n": run(2026, [((50, 31), NC)]),
    "single S London": run(2026, [((50, 31), S)], rent=30_000, region="LONDON"),
    "single S 6000": run(2026, [((50, 31), S)], rent=6_000),
    "single S beside": run(2026, [((50, 31), S)], [((50, 31), {})], [((50, 29), M)], [((50, 29), R)]),
    "single n beside": run(2026, [((50, 31), NC)], [((50, 31), {})], [((50, 29), M)], [((50, 29), R)], [((50, 29), C)]),
    "none beside none": run(2026, [((50, 31), {})], [((50, 48), {})]),
    "advice second false": run(2026, [((50, 31), S, *[{}, {"is_claimant_or_partner": False}])]),
    "advice both": run(2026, [((50, 31), S, *role(1, 0))]),
    "advice both no entry": run(2026, [((50, 31), {}, *role(1, 0))]),
    "advice both 6000": run(2026, [((50, 31), S, *role(1, 0))], rent=6_000),
    "advice both beside": run(2026, [((50, 31), S, *role(1, 0))], *OTHERS),
    "advice everyone": run(2026, [((50, 31), S, *role(1, 0))], *OTHERS_ROLES),
    "others alone": run(2026, *OTHERS),
    "two units": two_units(2026, 50, 31),
    "two units 6000": two_units(2026, 50, 31, rent=6_000),
    "two units S": two_units(2026, 50, 31, (S, S)),
    "two units beside": run(2026, [((50,), {}), ((31,), {})], *OTHERS),
    "two units 75 72": two_units(2026, 75, 72, rent=6_000),
    "single 75 72": run(2026, [((75, 72), S)], rent=6_000),
    "none 75 72": run(2026, [((75, 72), {})], rent=6_000),
    "single pay 31": run(2026, [((50, 31), S, {}, {"employment_income": 30_000})], rent=6_000),
    "two units pay 31": run(2026, [((50,), {}), ((31,), {}, {"employment_income": 30_000})], rent=6_000),
    "roles joint and S": run(2026, [((50, 31), S, *role(1, 1))]),
    "tie rich first": run(2026, tie(RICH, POOR), rent=6_000),
    "tie rich second": run(2026, tie(POOR, RICH), rent=6_000),
    "tie roles 1 0 1": run(2026, tie(RICH, POOR, (1, 0, 1)), rent=6_000),
    "tie roles 1 1 0": run(2026, tie(RICH, POOR, (1, 1, 0)), rent=6_000),
    "tie roles beside": run(2026, tie(RICH, POOR, (1, 0, 1)), *OTHERS_ROLES, rent=6_000),
    "tie one role only": run(2026, [((50, 29, 29), M, {}, RICH | {"is_claimant_or_partner": False}, {})], rent=6_000),
    "mixed 2026": run(2026, [((70, 45), M)], rent=6_000),
    "mixed 2026 pay": run(2026, [((70, 45), M, SP, PAY)], rent=6_000),
    "mixed 2017": run(2017, [((70, 45), M)], rent=6_000),
    "mixed 2017 pay": run(2017, [((70, 45), M, SP, PAY)], rent=6_000),
    "mixed 2018": run(2018, [((70, 45), M)], rent=6_000),
    "mixed 2026 SP": run(2026, [((70, 45), M, {"state_pension": 12_000}, {})], rent=6_000),
    "mixed 70 55": run(2026, [((70, 55), {})], rent=6_000),
    "lone C": run(2026, [((50,), C)]),
    "17 m": run(2026, [((35, 17, 5), M)], rent=6_000),
    "17 c": run(2026, [((35, 17, 5), C)], rent=6_000),
    "rich 29": run(2026, [((50, 29, 5), M, {"employment_income": 20_000}, RICH, {})], rent=6_000),
    "shared savings": run(2026, [((50, 29), M), ((33,), {})], rent=6_000, home={"savings": 18_000}),
    "80 75 beside": run(2026, [((80, 75), {})], [((50, 29), R)], rent=6_000),
    "plain 50 29": run(2026, [((50, 29), M)], rent=6_000),
    "axes S": axes(S),
    "axes none": axes({}),
    "set after F": later_set([False, True, True]),
    "set after T": later_set([True, True, True]),
    "copies": copies,
    "rebuilt": rebuilt,
    "reform": reform,
    "two years": two_years,
    "month 1": odd("2026-01"),
    "month 12": odd("month:2026-01:12"),
    "none value": odd("2025"),
    "2017": run(2017, [((50, 31), S)], [((50, 31), {})], names=["universal_credit"]),
    "2010": run(2010, [((50, 31), S)], names=["universal_credit"]),
    "2040": run(2040, [((50, 31), S)], [((50, 31), {})], names=["universal_credit"]),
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
