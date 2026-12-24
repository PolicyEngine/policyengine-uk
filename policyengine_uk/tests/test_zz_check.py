import itertools
import numpy as np
import pytest
from policyengine_uk import Simulation

P = "child_maintenance_service_"
T = {1: (17, 14.1, 13.2, 12.4), 2: (25, 21.2, 19.9, 18.9), 3: (31, 26.4, 24.9, 23.8)}
CUT, LOW, HIGH = (0, 11, 14, 16), {1: 12, 2: 16, 3: 19}, {1: 9, 2: 12, 3: 15}


def hand(route, gross, q, o, nights):
    whole = lambda x: x == int(x)
    rate = None
    if q >= 1 and whole(q):
        if route in ("NIL_RATE", "FLAT_RATE_BENEFIT", "FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS"):
            rate = {"N": 0, "F": 7}[route[0]] / (2 if route.endswith("PAYS") else 1)
        elif route == "INCOME" and gross >= 0 and o >= 0 and whole(o):
            k, j = min(int(q), 3), min(int(o), 3)
            if gross < 7:
                rate = 0
            elif gross <= 100:
                rate = 7
            elif gross < 200:
                rate = 7 + (gross - 100) * T[k][j] / 100
            else:
                a = min(gross, 3000) * (1 - CUT[j] / 100)
                rate = min(a, 800) * LOW[k] / 100 + max(a - 800, 0) * HIGH[k] / 100
    if rate is None:
        return None, None
    if not (0 <= nights <= 366 and whole(nights)):
        return rate, None
    if route == "NIL_RATE" or (route == "INCOME" and gross <= 100):
        return rate, rate
    if route != "INCOME":
        return rate, 0 if nights >= 52 else rate
    s = 0 if nights < 52 else 1 if nights < 104 else 2 if nights < 156 else 3 if nights < 175 else 3.5
    after = rate * (1 - s / 7) - (7 * q if nights >= 175 else 0)
    return rate, min(rate, max(after, 7)) if nights >= 52 else rate


def simulate(rows, year=2026, reform=None):
    people = {f"p{i}": {"age": {year: 35}, P + "assessed_route": {year: r}, P + "assessed_gross_weekly_income": {year: g}, P + "qualifying_children": {year: q}, P + "relevant_other_children": {year: o}, P + "shared_care_nights": {year: n}} for i, (r, g, q, o, n) in enumerate(rows)}
    kw = {} if reform is None else {"reform": reform}
    regions = ["LONDON", "WALES", "SCOTLAND"]
    return Simulation(situation={"people": people, "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(len(rows))}, "households": {f"h{i}": {"members": [f"p{i}"], "region": {year: regions[i % 3]}} for i in range(len(rows))}}, **kw)


def test_grid():
    rng = np.random.default_rng(1)
    routes = ["INCOME"] * 5 + ["NIL_RATE", "FLAT_RATE_BENEFIT", "FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS", "UNREPORTED"]
    gross = [-1, 0, 6.99, 7, 7.01, 99.99, 100, 100.01, 107, 150.5, 156, 199.99, 200, 200.01, 600, 800, 899, 3000, 3000.01, 9000]
    rows = [(rng.choice(routes), float(rng.choice(gross)), float(rng.choice([-1, 0, 1, 2, 3, 4, 7, 1.9, 0.5])), float(rng.choice([-1, 0, 1, 2, 3, 5, -0.1, 0.5])), float(rng.choice([-1, 0, 51, 52, 103, 104, 155, 156, 174, 175, 365, 366, 367, 999, -0.5, 51.9, 104.5]))) for _ in range(2500)]
    s = simulate(rows)
    v = {k: s.calculate(P + k, 2026) for k in ("weekly_rate", "weekly_rate_available", "weekly_rate_after_shared_care", "weekly_rate_after_shared_care_available")}
    bad, n = [], [0, 0]
    for i, row in enumerate(rows):
        r, a = hand(*row)
        for j, (k, x) in enumerate((("weekly_rate", r), ("weekly_rate_after_shared_care", a))):
            n[j] += x is not None
            if bool(v[k + "_available"][i]) != (x is not None) or abs(v[k][i] - (x or 0)) > 1e-3:
                bad.append((row, k, x, float(v[k][i]), bool(v[k + "_available"][i])))
    print(len(bad), n)
    out = [f"{len(bad)} differ of {len(rows)}; available {n}"] + [str(b) for b in bad[:20]]
    def show(label, rows, **k):
        s = simulate(rows, **k)
        y = k.get("year", 2026)
        out.append(label + " " + str([(round(float(a), 4), bool(b), round(float(c), 4), bool(d)) for a, b, c, d in zip(*(s.calculate(P + x, y) for x in ("weekly_rate", "weekly_rate_available", "weekly_rate_after_shared_care", "weekly_rate_after_shared_care_available")))]))
    reports = [("INCOME", 600, 2, 0, 367), ("FLAT_RATE_BENEFIT", 0, 2, 0, 367), ("FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS", 0, 2, 0, 999), ("INCOME", 156, 2, 0, -0.5), ("INCOME", 156, 2, -0.1, 104), ("INCOME", 156, 1.9, 0, 104), ("INCOME", 156, 2, 0, 104), ("FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS", 0, 2, -1, 0)]
    show("report's", reports)
    show("2025", reports[6:7], year=2025)
    show("2027", reports[6:7], year=2027)
    show("flat rate 10", [("INCOME", 156, 2, 0, 104), ("INCOME", 50, 2, 0, 104), ("FLAT_RATE_BENEFIT", 0, 1, 0, 0)], reform={"gov.dwp.child_maintenance_service.flat_rate.amount": {"2026": 10}})
    pytest.fail("\n".join(out))
