"""Throwaway reading aid with made-up households. Not for merging."""

import hashlib
import math
import random
from decimal import Decimal
from fractions import Fraction as F

import numpy as np
import pandas as pd
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.model_api import Scenario
from policyengine_uk.parameters.gov.dwp.state_pension.triple_lock.create_triple_lock import (
    UpratingYear,
    uprating_rates,
)

SP = "gov.dwp.state_pension"
TL = f"{SP}.triple_lock"
IN = "gov.economic_assumptions.statutory_uprating_inputs"
YOY = "gov.economic_assumptions.yoy_growth.triple_lock"
FAR = "2100-12-31"
S = 10**12  # whole-number scale: one unit is 1e-12


def whole(x):
    n = Decimal(repr(float(x))) * S
    assert n == int(n)
    return int(n)


def mine(rows):
    """My rule in whole numbers. rows: e, c, m, active, ie, ic, g, out (all
    rates in units of 1e-12). Rates come back in the same units."""
    pen, path, res = 1, None, []  # pen and path share one denominator
    near = []
    for e, c, m, active, ie, ic, g, out in rows:
        opts = [m] + ([e] if ie else []) + ([c] if ic else [])
        if active and g:
            path = (pen if path is None else path) * (S + e)
            # smallest k with pen*(1000+k)*S >= path*1000
            k = -((-path * 1000) // (pen * S)) - 1000
            opts.append(k * (S // 1000))
            over = F(path * 1000, pen * S) - (k - 1 + 1000)
            near.append(over)
            path_next = path
        else:
            path_next = None
        r = max(opts) if active else max(e, 0)
        if out is not None:
            r = out
        res.append(r)
        pen = pen * (S + r)
        path = path_next * 1 if path_next is not None else None
        if path is not None:
            pass
    return res, near


def years_of(rows, first=2030):
    return {
        first + i: UpratingYear(
            earnings=e / S,
            cpi=c / S,
            minimum_rate=m / S,
            active=a,
            include_earnings=ie,
            include_inflation=ic,
            earnings_path_guarantee=g,
            outturn=None if out is None else out / S,
        )
        for i, (e, c, m, a, ie, ic, g, out) in enumerate(rows)
    }


def compare(rows):
    rates = list(uprating_rates(years_of(rows)).values())
    want, near = mine(rows)
    bad = [i for i, (x, w) in enumerate(zip(rates, want)) if x != w / S]
    return bad, near, rates, want


T = S // 1000


def test_arithmetic():
    out = []
    rng = random.Random(20261224)
    # 1. the adjusted lock, tenths only
    n = bad = steps = tiny = exact = 0
    ex = []
    for _ in range(30000):
        rows = [
            (rng.randint(-60, 150) * T, rng.randint(-30, 120) * T, 25 * T, True, False, True, True, None)
            for _ in range(rng.randint(1, 30))
        ]
        b, near, rates, want = compare(rows)
        n += 1
        bad += bool(b)
        steps += len(rows)
        tiny += sum(0 < x < F(1, 10**6) for x in near)
        exact += sum(x == 1 for x in near)
        if b and len(ex) < 2:
            ex.append((len(rows), b[0], rates[b[0]], want[b[0]] / S))
    out.append(f"1 adjusted: series {n} steps {steps} wrong {bad} <1e-9 over a tenth {tiny} exactly on a tenth {exact} {ex}")
    # 1b. calm series, where the path binds often
    n = bad = steps = tiny = exact = 0
    for _ in range(30000):
        rows = [
            (rng.randint(10, 45) * T, rng.randint(10, 35) * T, 25 * T, True, False, True, True, None)
            for _ in range(rng.randint(1, 30))
        ]
        b, near, *_ = compare(rows)
        n += 1
        bad += bool(b)
        steps += len(rows)
        tiny += sum(0 < x < F(1, 10**6) for x in near)
        exact += sum(x == 1 for x in near)
    out.append(f"1b calm: series {n} steps {steps} wrong {bad} <1e-9 over a tenth {tiny} exactly on a tenth {exact}")
    # 2. every lever drawn each year, rates to 12 decimals
    n = bad = 0
    ex = []
    for _ in range(20000):
        fine = rng.random() < 0.5
        d = (lambda a, b: rng.randint(a * T, b * T)) if fine else (lambda a, b: rng.randint(a, b) * T)
        rows = [
            (
                d(-60, 150),
                d(-30, 120),
                d(-20, 40),
                rng.random() < 0.8,
                rng.random() < 0.4,
                rng.random() < 0.7,
                rng.random() < 0.7,
                d(-10, 80) if rng.random() < 0.15 else None,
            )
            for _ in range(rng.randint(1, 30))
        ]
        b, _, rates, want = compare(rows)
        n += 1
        bad += bool(b)
        if b and len(ex) < 3:
            i = b[0]
            ex.append((i, rates[i], want[i] / S, rows[i]))
    out.append(f"2 all levers: series {n} wrong {bad} {ex}")
    # 3. built boundaries: earnings are the pension's rises in another order,
    # so the last year's required rise is exactly that year's earnings.
    n = 0
    wrong = [0, 0, 0]
    for _ in range(5000):
        k = rng.randint(1, 29)
        rises = sorted((rng.randint(26, 90) for _ in range(k)))
        e = rises[:]  # lowest first, so the path never binds
        rises = rises[::-1]
        last = rng.randint(26, 120)
        base = [(x * T, c * T, 25 * T, True, False, True, True, None) for x, c in zip(e, rises)]
        for j, hair in enumerate((-1, 0, 1)):
            rows = base + [(last * T + hair, 0, 25 * T, True, False, True, True, None)]
            r = uprating_rates(years_of(rows))
            want = (last + (hair > 0)) / 1000
            assert [r[2030 + i] for i in range(k)] == [x / 1000 for x in rises]
            wrong[j] += r[2030 + k] != want
            n += 1
    out.append(f"3 boundary: cases {n} wrong below/on/above {wrong}")
    pytest.fail("\n".join(out), pytrace=False)


PENSIONER = {
    "people": {"p": {"age": {2026: 70}}},
    "benunits": {"b": {"members": ["p"]}},
    "households": {"h": {"members": ["p"]}},
}


def r5(p):
    return 5 * math.floor(p / 5 + F(1, 2))


def route(name, changes):
    if name == "dict":
        return Simulation(situation=PENSIONER, reform=changes)
    if name == "class":
        return Simulation(situation=PENSIONER, reform=Reform.from_dict(changes, country_id="uk"))
    return Simulation(
        situation=PENSIONER,
        scenario=Scenario(parameter_changes=changes, applied_before_data_load=name == "before"),
    )


LEVERS = {
    # include_earnings, include_inflation, minimum, guarantee, active
    "adjusted": (False, True, 0.025, True, True),
    "full": (True, True, 0.025, False, True),
    "double": (True, True, 0, False, True),
    "cpi": (False, True, 0, False, True),
    "freeze": (False, False, 0, False, True),
    "off": (False, True, 0.025, True, False),
    "min 2.75%": (False, True, 0.0275, True, True),
}


def series(seed):
    """30 reviews, 2029 to 2058, in tenths."""
    if seed == "hair":
        return [27, 27, 32, 32] + [31] * 26, [33, 30, 29, 20] + [20] * 26
    if seed == "tenth":  # same factors in another order, then exactly 4.1%
        return [26, 30, 35, 41] * 7 + [26, 30], [41, 35, 30, 0] * 7 + [41, 0]
    rng = random.Random(seed)
    lo, hi = (10, 45) if seed % 2 else (-50, 110)
    return [rng.randint(lo, hi) for _ in range(30)], [rng.randint(-10, 60) for _ in range(30)]


CASES = [(s, lever) for s, lever in zip(["hair", "tenth", 1, 2, 3, 4, 5, 6, 7, 8, 9], ["adjusted", "adjusted", "adjusted", "adjusted", "full", "double", "cpi", "freeze", "off", "min 2.75%", "adjusted"])]


@pytest.mark.parametrize("name", ["dict", "class"])
def test_routes(name):
    out = []
    for seed, lever in CASES:
        e, c = series(seed)
        ie, ic, m, g, a = LEVERS[lever]
        span = f"2030-01-01.{FAR}"
        changes = {
            f"{IN}.awe_total_pay_may_july": {f"{2029 + i}-01-01.{2029 + i}-12-31": x / 1000 for i, x in enumerate(e)},
            f"{IN}.cpi_september": {f"{2029 + i}-01-01.{2029 + i}-12-31": x / 1000 for i, x in enumerate(c)},
            f"{TL}.include_earnings": {span: ie},
            f"{TL}.include_inflation": {span: ic},
            f"{TL}.minimum_rate": {span: m},
            f"{TL}.earnings_path_guarantee": {span: g},
            f"{TL}.active": {span: a},
        }
        p = route(name, changes).tax_benefit_system.parameters
        want, _ = mine([(x * T, y * T, whole(m), a, ie, ic, g, None) for x, y in zip(e, c)])
        got = [p.get_child(YOY)(f"{y}-01-01") for y in range(2030, 2060)]
        bad = [2030 + i for i in range(30) if got[i] != want[i] / S]
        wk = {}
        for scheme, start in (("new_state_pension", 26570), ("basic_state_pension", 20360), ("category_d", 12190)):
            pence, wrong = start, []
            for i in range(30):
                pence = r5(pence * F(S + want[i], S))
                if round(p.get_child(f"{SP}.{scheme}.amount")(f"{2030 + i}-06-01") * 100, 6) != pence:
                    wrong.append(2030 + i)
            wk[scheme[:5]] = len(wrong)
            if scheme == "new_state_pension":
                last = pence / 100
        out.append(f"{name} {seed} {lever}: wrong rates {bad[:6]} n={len(bad)} wrong weekly {wk}; April 2059 £{last}")
    pytest.fail("\n".join(out), pytrace=False)


def test_claims():
    out = []

    def show(label, changes, years=range(2030, 2036), how=("dict", "class")):
        for name in how:
            p = route(name, changes).tax_benefit_system.parameters if changes else Simulation(situation=PENSIONER).tax_benefit_system.parameters
            out.append(
                f"{label} [{name if changes else '-'}] "
                + " ".join(
                    f"{y}:{p.get_child(YOY)(f'{y}-01-01') * 100:.4g}%/{p.get_child(SP + '.new_state_pension.amount')(f'{y}-06-01'):.2f}/{p.get_child(SP + '.basic_state_pension.amount')(f'{y}-06-01'):.2f}/{p.get_child(SP + '.category_d.amount')(f'{y}-06-01'):.2f}"
                    for y in years
                )
            )
        return p

    base = show("baseline", None, range(2026, 2041), ("dict",))
    span = f"2030-01-01.{FAR}"
    show("only freeze levers, no guarantee named", {f"{TL}.include_inflation": {span: False}, f"{TL}.include_earnings": {span: False}, f"{TL}.minimum_rate": {span: 0}})
    show("off in 2030-31 fiscal 2031 only", {f"{TL}.active": {"2031-01-01.2031-12-31": False}})
    show("outturn 0 in 2030, lock on", {f"{TL}.outturn": {"2030-01-01.2030-12-31": 0}})
    show("outturn 0 in 2030, lock off", {f"{TL}.outturn": {"2030-01-01.2030-12-31": 0}, f"{TL}.active": {span: False}})
    show("include_earnings true only", {f"{TL}.include_earnings": {span: True}})
    full = {f"{TL}.include_earnings": {span: True}, f"{TL}.earnings_path_guarantee": {span: False}}
    f_ = show("full lock", full, range(2026, 2041))
    ups, first = 0, None
    for y in range(2015, 2077):
        for s in ("new_state_pension", "basic_state_pension", "category_d"):
            x, z = (q.get_child(f"{SP}.{s}.amount")(f"{y}-06-01") for q in (base, f_))
            if x is None or z is None:
                continue
            ups += x > z
            if x != z and first is None:
                first = y
    out.append(f"weekly rates above the full lock in {ups} rate-years; first year that differs {first}")
    for r in ("SINGLE", "COUPLE"):
        g = f"gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.{r}"
        out.append(f"guarantee {r} differs: {sum(base.get_child(g)(f'{y}-06-01') != f_.get_child(g)(f'{y}-06-01') for y in range(2015, 2077))} years; 2032 {base.get_child(g)('2032-06-01')}")
    pytest.fail("\n".join(out), pytrace=False)


REGIONS = ["NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "LONDON", "SOUTH_EAST"]
TENURES = ["OWNED_OUTRIGHT", "RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_WITH_MORTGAGE", "RENT_FROM_HA"]


def homes(fy, seed=7):
    rng = random.Random(seed + fy)
    full = {2015: (155.65, 115.95), 2026: (241.30, 184.90), 2033: (294.15, 225.40)}[fy]
    P, B, H, kinds = [], [], [], []
    pid = bid = 0
    reports = [0, 0.4, 1, 1, "a", "b", 1.3, -100]
    for h in range(1, 181):
        kind = ["single", "couple", "two families", "working age", "single, private pension", "catd"][h % 6]
        region = REGIONS[(h // 6) % 6]
        bid += 1
        first = bid
        saved = rng.choice([0, 0, 9999, 10000, 10001, 16000, 16001, 40000])

        def add(age, new=True, **kw):
            nonlocal pid
            pid += 1
            row = dict(
                person_id=pid, person_benunit_id=bid, person_household_id=h, age=age,
                state_pension_reported=0.0, private_pension_income=0.0, employment_income=0.0,
                self_employment_income=0.0, savings_interest_income=0.0,
                state_pension_use_assessed_category_d=False,
                category_d_state_pension_assessed_conditions_met=False,
            )
            row.update(kw)
            P.append(row)

        def pension(age):
            old = fy - age <= 1950
            f = full[1] if old else full[0]
            x = rng.choice(reports)
            return round(52 * (f + 0.01 if x == "a" else f - 0.01 if x == "b" else x / 52 if x == -100 else f * x), 2)

        old_age = lambda: rng.choice([68, 70, 75, 80, 85]) if fy > 2015 else rng.choice([66, 70, 75])
        if kind == "working age":
            for _ in range(rng.choice([1, 2])):
                add(rng.choice([25, 40, 55]), employment_income=rng.choice([0, 12570, 12571, 30000, 60000, 110000]), self_employment_income=rng.choice([0, 0, -5000, 8000]))
            for _ in range(rng.choice([0, 1, 3])):
                add(rng.choice([1, 5, 12]))
        else:
            for _ in range(2 if kind == "couple" else 1):
                a = old_age()
                kw = dict(state_pension_reported=pension(a))
                if kind == "single, private pension" or rng.random() < 0.3:
                    kw["private_pension_income"] = rng.choice([1, 500, 2600, 5000, 12000, 38000, 90000])
                if rng.random() < 0.15:
                    kw["self_employment_income"] = rng.choice([-5000, 3000])
                if rng.random() < 0.2:
                    kw["savings_interest_income"] = rng.choice([0, 200, 5000])
                if kind == "catd" and fy >= 2026:
                    a = 82
                    kw = dict(state_pension_reported=0.0, state_pension_use_assessed_category_d=True, category_d_state_pension_assessed_conditions_met=True)
                add(a, **kw)
            if kind == "two families":
                bid += 1
                add(rng.choice([25, 45]), employment_income=rng.choice([0, 9000, 25000]))
                for _ in range(rng.choice([0, 2])):
                    add(rng.choice([3, 9]))
        for b in range(first, bid + 1):
            B.append(dict(benunit_id=b, claims_all_entitled_benefits=True))
        t = rng.choice(TENURES)
        H.append(dict(household_id=h, region=region, tenure_type=t, rent=0.0 if t.startswith("OWNED") else rng.choice([4000.0, 7800.0, 15000.0]), council_tax=rng.choice([0.0, 900.0, 1800.0, 3200.0]), savings=float(saved), household_weight=1.0))
        kinds.append((kind, region, t))
    return (
        UKSingleYearDataset(person=pd.DataFrame(P), benunit=pd.DataFrame(B), household=pd.DataFrame(H), fiscal_year=fy),
        kinds,
    )


VARS = ["state_pension", "new_state_pension", "basic_state_pension", "category_d_state_pension", "additional_state_pension", "pension_credit", "housing_benefit", "council_tax_benefit", "income_tax", "household_net_income"]
ADJ = {f"{TL}.include_earnings": {f"2030-01-01.{FAR}": False}, f"{TL}.earnings_path_guarantee": {f"2030-01-01.{FAR}": True}}
FULL = {f"{TL}.include_earnings": {f"2030-01-01.{FAR}": True}, f"{TL}.earnings_path_guarantee": {f"2030-01-01.{FAR}": False}}


@pytest.mark.parametrize("fy", [2015, 2026, 2033])
def test_homes(fy):
    years = {2015: list(range(2015, 2027)) + [2029, 2032, 2036], 2026: [2026, 2027, 2028, 2029, 2030, 2031, 2032, 2033, 2034, 2036, 2040], 2033: [2033, 2034, 2035, 2036, 2040]}[fy]
    out = []
    res = {}
    for label, change in (("baseline", None), ("adjusted", ADJ), ("full", FULL)):
        data, kinds = homes(fy)
        sim = Simulation(dataset=data, reform=change) if change else Simulation(dataset=data)
        res[label] = {(v, y): np.round(sim.calculate(v, y, map_to="household").astype(float), 2) + 0.0 for v in VARS for y in years}
        for part, ys in (("to 2031", [y for y in years if y <= 2031]), ("from 2032", [y for y in years if y > 2031])):
            out.append(f"fy{fy} {label} {part}: " + " ".join(f"{v[:9]}={hashlib.sha256(b''.join(res[label][v, y].tobytes() for y in ys)).hexdigest()[:8]}/{sum(res[label][v, y].sum() for y in ys):.2f}" for v in VARS))
    new, old = res["adjusted"], res["full"]
    for y in years:
        if y < 2030:
            assert all(np.array_equal(new[v, y], old[v, y]) for v in VARS), y
    for y in [y for y in years if y >= 2030]:
        d = new["household_net_income", y] - old["household_net_income", y]
        s = new["state_pension", y] - old["state_pension", y]
        out.append(f"fy{fy} {y}: homes {len(d)} lose {(d < -0.05).sum()} gain {(d > 0.05).sum()} net {d.min():.2f}..{d.max():.2f}; pension down {(s < -0.05).sum()} up {(s > 0.05).sum()} {s.min():.2f}..{s.max():.2f}")
    y = years[-2]
    d = new["household_net_income", y] - old["household_net_income", y]
    order = list(np.argsort(d))
    for i in order[:6] + [j for j in order[::-1][:6] if d[j] > 0.05]:
        out.append(f"fy{fy} {y} home {i + 1} {kinds[i]} " + " ".join(f"{v[:10]}:{old[v, y][i]:.2f}{new[v, y][i] - old[v, y][i]:+.2f}" for v in VARS if old[v, y][i] or new[v, y][i]))
    by = {}
    for (k, *_), x in zip(kinds, d):
        by.setdefault(k, []).append(x)
    out.append(f"fy{fy} {y} by kind " + "; ".join(f"{k}: n{len(x)} lose{sum(z < -0.05 for z in x)} gain{sum(z > 0.05 for z in x)} min{min(x):.2f} max{max(x):.2f}" for k, x in by.items()))
    pytest.fail("\n".join(out), pytrace=False)
