import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset

P = "child_maintenance_service_"
OUT = (
    "weekly_rate",
    "weekly_rate_available",
    "weekly_rate_after_shared_care",
    "weekly_rate_after_shared_care_available",
    "basic_rate_weekly_component",
    "basic_rate_component_available",
)
T = {1: (17, 14.1, 13.2, 12.4), 2: (25, 21.2, 19.9, 18.9), 3: (31, 26.4, 24.9, 23.8)}
CUT, LOW, HIGH = (0, 11, 14, 16), {1: 12, 2: 16, 3: 19}, {1: 9, 2: 12, 3: 15}


def hand(country, route, confirmed, gross, q, o, nights):
    gross, q, o, nights = (float(np.float32(x)) for x in (gross, q, o, nights))
    if country == "NORTHERN_IRELAND" or not (q >= 1 and q == int(q)):
        return None, None, None
    facts = o >= 0 and o == int(o) and gross >= 0
    basic = None
    if facts and gross >= 200 and (route == "INCOME" or (route == "UNREPORTED" and confirmed)):
        k, j = min(int(q), 3), min(int(o), 3)
        a = min(gross, 3000) * (1 - CUT[j] / 100)
        basic = min(a, 800) * LOW[k] / 100 + max(a - 800, 0) * HIGH[k] / 100
    rate = basic
    if route == "NIL_RATE":
        rate = 0
    elif route == "FLAT_RATE_BENEFIT":
        rate = 7
    elif route == "FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS":
        rate = 3.5
    elif route == "INCOME" and facts and gross < 200:
        k, j = min(int(q), 3), min(int(o), 3)
        rate = 0 if gross < 7 else 7 if gross <= 100 else 7 + (gross - 100) * T[k][j] / 100
    if rate is None:
        return None, None, None
    if not (0 <= nights <= 366 and nights == int(nights)):
        return rate, None, basic
    if route.startswith("FLAT"):
        return rate, 0 if nights >= 52 else rate, basic
    if route == "NIL_RATE" or gross <= 100 or nights < 52:
        return rate, rate, basic
    s = 1 if nights < 104 else 2 if nights < 156 else 3 if nights < 175 else 3.5
    after = rate * (1 - s / 7) - (7 * q if nights >= 175 else 0)
    return rate, min(rate, max(after, 7)), basic


NAMES = ("assessed_route", "basic_rate_assessment_confirmed", "assessed_gross_weekly_income", "qualifying_children", "relevant_other_children", "shared_care_nights")


def simulate(rows, year=2026, reform=None, size=1):
    # size people share a benefit unit and household; the first gives the country.
    people = {
        f"p{i}": {"age": {year: 35}} | {P + n: {year: v} for n, v in zip(NAMES, r[1:], strict=True)}
        for i, r in enumerate(rows)
    }
    groups = [list(range(i, min(i + size, len(rows)))) for i in range(0, len(rows), size)]
    kw = {} if reform is None else {"reform": reform}
    return Simulation(
        situation={
            "people": people,
            "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(len(rows))},
            "households": {
                f"h{g[0]}": {"members": [f"p{i}" for i in g], "country": {year: rows[g[0]][0]}} for g in groups
            },
        },
        **kw,
    )


def read(s, period):
    return [s.calculate(P + k, period) for k in OUT]


def test_grid_and_show():
    out = []
    rng = np.random.default_rng(1224)
    routes = ["INCOME"] * 5 + ["UNREPORTED"] * 2 + ["NIL_RATE", "FLAT_RATE_BENEFIT", "FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS"]
    gross = [-1, 0, 6.99, 7, 7.01, 99.99, 100, 100.01, 156, 199.99, 200, 200.01, 600, 800, 899, 3000, 3000.01, 9000]
    qs = [-1, 0, 1, 2, 3, 4, 7, 1.9, 0.5, 0.99999999, 1.99999999, 1.999999, 2.0000001]
    os = [-1, 0, 1, 2, 3, 5, -0.1, 0.5, 1e-8, -1e-8, 1.99999999]
    ns = [-1, 0, 51, 52, 103, 104, 155, 156, 174, 175, 365, 366, 367, -0.5, 51.9, 51.999999, 51.99999, 366.00001, 366.0001, 1e-8, -1e-8, -0.99999999]
    countries = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
    pick = lambda xs: xs[rng.integers(len(xs))]
    rows = []
    for i in range(4000):
        c = pick(countries) if i % 2 == 0 else rows[-1][0]
        rows.append((c, pick(routes), bool(rng.integers(2)), pick(gross), pick(qs), pick(os), pick(ns)))
    s = simulate(rows, size=2)
    v = read(s, 2026)
    bad, n = [], [0, 0, 0]
    for i, row in enumerate(rows):
        for j, x in enumerate(hand(*row)):
            n[j] += x is not None
            if bool(v[2 * j + 1][i]) != (x is not None) or abs(v[2 * j][i] - (x or 0)) > 1e-3:
                bad.append((row, OUT[2 * j], x, float(v[2 * j][i]), bool(v[2 * j + 1][i])))
    out.append(f"GRID {len(bad)} differ of {len(rows)}; available {n}")
    out += [str(b) for b in bad[:15]]
    month = read(s, "2026-05")
    out.append(f"MONTH same as year: {[bool(np.allclose(a, b)) for a, b in zip(month, v, strict=True)]}")

    def show(label, rows, **k):
        y = k.get("year", 2026)
        got = zip(*read(simulate(rows, **k), y), strict=True)
        for row, g in zip(rows, got, strict=True):
            out.append(f"{label} {row[1:]} -> " + " ".join(str(round(float(x), 5)) if i % 2 == 0 else "TF"[not x] for i, x in enumerate(g)))

    E = "ENGLAND"
    inc = lambda g, q=2, o=0, nn=104: (E, "INCOME", False, g, q, o, nn)
    show("P2", [inc(156, nn=51.999999), inc(156, nn=366.00001), inc(156, q=1.99999999)])
    show("P2-refused", [inc(156, nn=51.99999), inc(156, nn=366.0001), inc(156, q=1.999999)])
    show("P3", [(E, "FLAT_RATE_BENEFIT", False, -1, 1, 0.5, 0), (E, "NIL_RATE", False, -1, 1, 0.5, 0), inc(156, 1, 0.5), (E, "UNREPORTED", True, 600, 2, 0.5, 0)])
    show("BODY", [inc(156)])
    for y in (2025, 2027):
        show(str(y), [inc(156), (E, "NIL_RATE", False, -1, 1, 0, 0)], year=y)
    R = "gov.dwp.child_maintenance_service."
    show("nil limit 7.1", [inc(7.1), inc(7.09)], reform={R + "nil_rate.gross_weekly_income_limit": {"2026": 7.1}})
    show("flat max 120.1", [inc(120.1), inc(120.11), inc(130.1)], reform={R + "flat_rate.maximum_gross_weekly_income": {"2026": 120.1}})
    show("basic from 180.3", [inc(180.3), inc(180.29)], reform={R + "basic_rate.minimum_gross_weekly_income": {"2026": 180.3}})
    show("minimum after care 12", [inc(156, nn=175), inc(110, nn=175), inc(50, nn=175)], reform={R + "shared_care.minimum_weekly_amount": {"2026": 12}})

    # The same facts from a dataset with 64-bit and whole-number columns.
    rows = [inc(156, nn=51.999999), inc(156, nn=366.0001), inc(156, q=1.99999999), inc(156), inc(156, nn=0)]
    k = len(rows)
    ids = np.arange(1, k + 1)
    person = {"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": [35] * k}
    person |= {P + n: np.array([r[j + 1] for r in rows]) for j, n in enumerate(NAMES)}
    person[P + "relevant_other_children"] = np.zeros(k, dtype="int64")
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(person),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame({"household_id": ids, "household_weight": np.ones(k), "region": ["LONDON"] * k, "tenure_type": ["OWNED_OUTRIGHT"] * k, "rent": np.zeros(k), "council_tax": np.zeros(k)}),
        fiscal_year=2026,
    )
    s = Simulation(dataset=dataset)
    for row, g in zip(rows, zip(*read(s, 2026), strict=True), strict=True):
        out.append(f"DATASET {row[1:]} -> {[round(float(x), 5) for x in g]}")
    out.append(f"DATASET stored nights {s.calculate(P + 'shared_care_nights', 2026).dtype}")
    pytest.fail("\n".join(out))
