import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.tests.test_child_maintenance_service_rates import (
    CONFIRMED,
    PREFIX,
    _income_route,
    _simulation,
)

OUT = ("weekly_rate", "weekly_rate_after_shared_care")


def show(sim, year="2026"):
    rows = []
    for o in OUT:
        a = sim.calculate(f"{PREFIX}{o}_available", year).tolist()
        v = np.round(sim.calculate(f"{PREFIX}{o}", year), 4).tolist()
        rows.append(f"{o}: {list(zip(a, v))}")
    a = sim.calculate(f"{PREFIX}basic_rate_component_available", year).tolist()
    return "; ".join(rows) + f"; basic {a}"


def attempt(lines, label, f):
    try:
        lines.append(f"{label} -> {f()}")
    except BaseException as e:
        lines.append(f"{label} -> {type(e).__name__}: {str(e)[:150]!r}")


def test_reviewer():
    lines = []
    facts = {"qualifying_children": 2, "shared_care_nights": 104}
    people = [
        facts,
        facts | {"assessed_gross_weekly_income": 156, "relevant_other_children": 0},
        facts | {"assessed_gross_weekly_income": 600, "relevant_other_children": 0},
    ]
    for code in (-1, 5, 99, 1, 2, 3, 4, 0):
        lines.append(
            f"code {code} situation {show(_simulation(*[p | {'assessed_route': code} for p in people]))}"
        )
        s = _simulation(*people)
        s.set_input(f"{PREFIX}assessed_route", "2026", np.array([code] * 3))
        lines.append(f"code {code} set_input {show(s)}")
    for n in (104.000003, 104.000004, 51.999999, 51.99999, 366.00001, 366.0001):
        lines.append(f"nights {n} {show(_simulation(_income_route(156) | {'shared_care_nights': n}))}")
    pytest.fail("\n" + "\n".join(lines), pytrace=False)


def test_odd_entries():
    lines = []
    base = _income_route(156)
    for v in (4.5, 3.9, 0.9, -0.5, 65_540, 70_000, float("inf"), float("nan"), "5", "4", "FOO", "", None, True, "Nil rate", "income"):
        attempt(lines, f"situation {v!r}", lambda v=v: show(_simulation(base | {"assessed_route": v})))
    for v in (4.5, 4.0, 65_540, float("inf"), float("nan"), "5", "FOO", "", None, True):
        def f(v=v):
            s = _simulation(base)
            s.set_input(f"{PREFIX}assessed_route", "2026", np.array([v]))
            return show(s)
        attempt(lines, f"set_input {v!r}", f)
    for r in (-1, 99, 12):
        def f(r=r):
            p = {k: v for k, v in base.items()}
            s = Simulation(situation={"people": {"a": {"age": {"2026": 35}, **{PREFIX + k: {"2026": v} for k, v in p.items()}}}, "households": {"h": {"members": ["a"], "region": {"2026": r}}}})
            return show(s) + str(s.calculate("country", "2026"))
        attempt(lines, f"region {r}", f)
    pytest.fail("\n" + "\n".join(lines), pytrace=False)


def test_years_nations_months():
    lines = []
    for c in ("ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "UNKNOWN"):
        lines.append(c + show(_simulation(_income_route(156) | {"country": c}, CONFIRMED | {"country": c}, {"assessed_route": "NIL_RATE", "qualifying_children": 1, "shared_care_nights": 0, "country": c})))
    s = _simulation(_income_route(156), CONFIRMED)
    lines.append("other years " + "; ".join(f"{y} {show(s, y)}" for y in ("2024", "2025", "2027", "2030")))
    for y in (2025, 2027):
        s = _simulation(_income_route(156))
        for k, v in _income_route(156).items():
            s.set_input(PREFIX + k, y, np.array([v]))
        lines.append(f"assessed in {y} {show(s, y)}")
    s = _simulation(_income_route(156))
    lines.append(f"month {s.calculate(PREFIX + 'weekly_rate', '2026-03')} {s.calculate(PREFIX + 'weekly_rate_after_shared_care', '2026-03')}")
    # two people in one household, only the second assessed
    p = {"age": {"2026": 35}}
    q = p | {PREFIX + k: {"2026": v} for k, v in _income_route(156).items()}
    s = Simulation(situation={"people": {"a": p, "b": q, "c": {"age": {"2026": 5}}}, "benunits": {"x": {"members": ["a", "b", "c"]}}, "households": {"h": {"members": ["a", "b", "c"], "region": {"2026": "WALES"}}}})
    lines.append("second only " + show(s))
    for path, val in (("nil_rate.gross_weekly_income_limit", 50), ("flat_rate.maximum_gross_weekly_income", 150), ("shared_care.minimum_weekly_amount", 30), ("basic_rate.minimum_gross_weekly_income", 100)):
        s = _simulation(_income_route(40), _income_route(120), _income_route(156), _income_route(600), reform={"gov.dwp.child_maintenance_service." + path: {"2026": val}})
        lines.append(f"reform {path}={val} {show(s)}")
    pytest.fail("\n" + "\n".join(lines), pytrace=False)


def data(route, extra=None):
    person = {"person_id": [1], "person_benunit_id": [1], "person_household_id": [1], "age": [35]}
    person |= {PREFIX + k: [v] for k, v in _income_route(156).items()}
    person[PREFIX + "assessed_route"] = route
    person |= extra or {}
    return UKSingleYearDataset(
        person=pd.DataFrame(person),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame({"household_id": [1], "household_weight": [1.0], "region": ["LONDON"], "tenure_type": ["OWNED_OUTRIGHT"], "rent": [0.0], "council_tax": [0.0]}),
        fiscal_year=2026,
    )


def test_datasets():
    lines = []
    for r in (["INCOME"], [1], [-1], [5], [-6], [4.5], [1.0], [float("nan")], ["FOO"], [None], np.array([65_540])):
        attempt(lines, f"dataset {r!r}", lambda r=r: show(Simulation(dataset=data(r))))
    for name, v in (("qualifying_children", 1.5), ("qualifying_children", float("inf")), ("assessed_gross_weekly_income", float("nan")), ("relevant_other_children", -np.inf), ("shared_care_nights", 367)):
        attempt(lines, f"dataset {name} {v}", lambda name=name, v=v: show(Simulation(dataset=data(["INCOME"], {PREFIX + name: [v]}))))
    d = extend_single_year_dataset(data(["INCOME"]), parameters, end_year=2027)
    lines.append(f"projected {[c for c in d[2027].person.columns if c.startswith(PREFIX)]}")
    pytest.fail("\n" + "\n".join(lines), pytrace=False)


def test_independent():
    t = {1: [17, 14.1, 13.2, 12.4], 2: [25, 21.2, 19.9, 18.9], 3: [31, 26.4, 24.9, 23.8]}
    rng = np.random.default_rng(5)
    n = 1500
    inc = rng.choice([0, 6.99, 7, 50, 99.99, 100, 100.01, 150, 199.99, 200, 200.01, 800, 3000, 3000.01, 9999] + list(range(0, 1200, 7)), n)
    kids = rng.integers(1, 6, n)
    oth = rng.integers(0, 6, n)
    nights = rng.choice([0, 1, 51, 52, 103, 104, 155, 156, 174, 175, 365, 366], n)
    route = rng.choice(["INCOME", "INCOME", "INCOME", "FLAT_RATE_BENEFIT", "FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS", "NIL_RATE"], n)
    members = {f"p{i}": {"age": {"2026": 35}} for i in range(n)}
    s = Simulation(situation={"people": members, "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(n)}, "households": {f"h{i}": {"members": [f"p{i}"]} for i in range(n)}})
    for k, v in (("assessed_route", route), ("assessed_gross_weekly_income", inc), ("qualifying_children", kids), ("relevant_other_children", oth), ("shared_care_nights", nights)):
        s.set_input(PREFIX + k, "2026", v)

    def rate(i):
        r, g, k, o, m = route[i], inc[i], min(kids[i], 3), min(oth[i], 3), nights[i]
        if r == "NIL_RATE":
            return 0, 0
        if r.startswith("FLAT"):
            f = 3.5 if "PARTNER" in r else 7
            return f, 0 if m >= 52 else f
        if g < 7:
            return 0, 0
        if g <= 100:
            return 7, 7
        if g < 200:
            w = 7 + (g - 100) * t[k][o] / 100
        else:
            c = min(g, 3000) * (1 - [0, 0.11, 0.14, 0.16][o])
            w = min(c, 800) * [0.12, 0.16, 0.19][k - 1] + max(c - 800, 0) * [0.09, 0.12, 0.15][k - 1]
        x = w * (1 - (0 if m < 52 else 1 / 7 if m < 104 else 2 / 7 if m < 156 else 3 / 7 if m < 175 else 0.5))
        if m >= 175:
            x -= 7 * kids[i]
        return w, max(x, 7)

    exp = np.array([rate(i) for i in range(n)])
    for j, o in enumerate(OUT):
        assert s.calculate(f"{PREFIX}{o}_available", "2026").all()
        np.testing.assert_allclose(s.calculate(f"{PREFIX}{o}", "2026"), exp[:, j], atol=2e-3)
