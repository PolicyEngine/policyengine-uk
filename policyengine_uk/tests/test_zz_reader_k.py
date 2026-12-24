"""Throwaway reader table: not for merging."""
import base64
import random
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation

REGIONS = ["NORTH_WEST", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "LONDON"]
POINTS = [0, 0, -5000, 12570, 49999, 50000, 50100, 55000, 59999, 60000, 60001, 60200, 70000, 80000, 100000, 125140, 1000000]
KINDS = ["employment_income_before_lsr", "self_employment_income", "dividend_income", "private_pension_income", "savings_interest_income"]
YEARS = [2015, 2018, 2021, 2023, 2024, 2026, 2028]
CHARGE = "gov.hmrc.income_tax.charges.CB_HITC."


def put(r, income):
    if income < 0:
        return {"self_employment_income": income}
    if income and r.random() < 0.25:
        part = r.randrange(0, int(income) + 1)
        a, b = r.sample(KINDS, 2)
        return {a: part, b: income - part}
    return {r.choice(KINDS): income}


def homes(year, n=170):
    r = random.Random(7 * year)
    out = []
    for i in range(n):
        units = []
        for u in range(1 + (r.random() < 0.25)):
            couple = r.random() < 0.85
            inc = r.choice(POINTS) if r.random() < 0.8 else r.randrange(100, 90000)
            tie = r.random() < 0.6
            other = inc if tie else inc + r.choice([1, -1, 200, -3000, 20000])
            ages = [r.randrange(20, 64), r.randrange(20, 64)]
            if r.random() < 0.2:
                ages[1] = ages[0]
            claim = r.choice(["first", "second", "none", "both"]) if couple else "first"
            units.append((couple, [(ages[0], put(r, inc)), (ages[1], put(r, other))][: 1 + couple], r.randrange(0, 4), claim, tie))
        out.append((r.choice(REGIONS), r.choice([0, 6000, 15000]), units))
    return out


def build(year, hs, flip):
    s = {"people": {}, "benunits": {}, "households": {}}
    info = []
    for i, (region, rent, units) in enumerate(hs):
        hm = []
        for u, (couple, adults, kids, claim, tie) in enumerate(units):
            names = []
            for a, (age, inc) in enumerate(adults):
                nm = f"h{i}u{u}a{a}"
                rep = 1000 if claim in ("both", ["first", "second"][a]) and kids else 0
                s["people"][nm] = {"age": {year: age}, "is_claimant_or_partner": {year: True}, "is_parent": {year: kids > 0}, "child_benefit_reported": {year: rep}, **{k: {year: v} for k, v in inc.items()}}
                names.append(nm)
            order = names[::-1] if flip else names
            for c in range(kids):
                nm = f"h{i}u{u}c{c}"
                s["people"][nm] = {"age": {year: 3 + 4 * c}, "is_claimant_or_partner": {year: False}}
                order = order + [nm]
            s["benunits"][f"h{i}u{u}"] = {"members": order}
            hm += order
            info.append((f"h{i}u{u}", names, [x[0] for x in adults], claim if kids else "none", tie))
        s["households"][f"h{i}"] = {"members": hm, "region": {year: region}, "rent": {year: rent}}
    # people in the order of the households, so flipping changes entry order
    order = [m for h in s["households"].values() for m in h["members"]]
    s["people"] = {m: s["people"][m] for m in order}
    return s, info, order


def run(year, hs, flip=False, reform=None, start=None, step=None):
    s, info, order = build(year, hs, flip)
    sim = Simulation(situation=s, reform=reform)
    g = lambda v: np.asarray(sim.calculate(v, year), dtype=float)
    P = {v: dict(zip(order, g(v))) for v in ("CB_HITC", "is_higher_earner", "adjusted_net_income", "income_tax")}
    cb = dict(zip(s["benunits"], g("child_benefit")))
    hh = g("household_net_income")
    start = start or (60000 if year >= 2024 else 50000)
    step = step or (200 if year >= 2024 else 100)
    wrong = {}
    ties = charged = badsum = 0
    example = ""
    for unit, names, ages, claim, tie in info:
        ani = [round(P["adjusted_net_income"][n] * 100) for n in names]
        if len(names) == 1:
            who, why = 0, "single"
        elif ani[0] != ani[1]:
            who, why = int(ani[1] > ani[0]), "higher"
        elif claim in ("first", "second"):
            who, why = int(claim == "second"), "claimant"
        elif ages[0] != ages[1]:
            who, why = int(ages[1] > ages[0]), "elder"
        else:
            who, why = int(flip), "same age"
        pct = min(max(ani[who] - start * 100, 0) // (step * 100), 100)
        due = int(cb[unit] + 0.005) * pct // 100
        got = [P["CB_HITC"][n] for n in names]
        want = [due if k == who else 0 for k in range(len(names))]
        charged += due > 0
        ties += why in ("claimant", "elder", "same age")
        k = why + ("+" if due else "")
        c = wrong.setdefault(k, [0, 0, 0])
        c[0] += 1
        c[1] += not P["is_higher_earner"][names[who]]
        bad = any(abs(a - b) > 0.01 for a, b in zip(got, want))
        c[2] += bad
        badsum += abs(sum(got) - sum(want)) > 0.01
        if bad and not example:
            example = f"{unit} {why} ages {ages} claim {claim} ani {ani} got {got} want {want}"
    return wrong, ties, charged, badsum, example, P, hh, order


def pack(a):
    return np.round(np.asarray(a, dtype=float) * 100).astype(np.int64).astype("<i4").tobytes()


def test_table():
    lines, blob = [], b""
    for y in YEARS:
        hs = homes(y)
        a = run(y, hs)
        b = run(y, hs, True)
        moved = sum(a[5]["is_higher_earner"][n] != b[5]["is_higher_earner"][n] for n in a[7])
        taxmove = max(abs(a[5]["income_tax"][n] - b[5]["income_tax"][n]) for n in a[7])
        lines.append(f"{y} [units, wrong payer, wrong charge] {a[0]} ties {a[1]} charged {a[2]} total wrong {a[3]}; flipped: payer moved {moved}, tax moved up to {taxmove:.0f}; wrong flipped { {k: v[1:] for k, v in b[0].items() if v[1] or v[2]} } {a[4]}"[:380])
        for v in ("CB_HITC", "income_tax"):
            blob += pack([a[5][v][n] for n in a[7]])
        blob += pack(a[6])
    hs = homes(2026)
    r = run(2026, hs, reform={CHARGE + "phase_out_start": {"2026": 40000}, CHARGE + "phase_out_end": {"2026": 90000}}, start=40000, step=500)
    lines.append(f"reform 40,000 to 90,000 {r[0]} total wrong {r[3]} {r[4]}"[:380])
    r = run(2026, hs, reform={"gov.contrib.conservatives.cb_hitc_household": {"2026": True}})
    lines.append(f"household reform: units charged {sum(1 for v in r[5]['CB_HITC'].values() if v > 0)}, payer wrong { {k: v[1] for k, v in r[0].items()} }"[:380])
    # the description's Housing Benefit couple, 2018-19, in both orders
    for flip in (False, True):
        hs = [("NORTH_WEST", 6000, [(True, [(40, {"employment_income_before_lsr": 70000}), (45, {"dividend_income": 70000})], 1, "none", True)])]
        s, _, order = build(2018, hs, flip)
        sim = Simulation(situation=s)
        lines.append(f"HB couple flip {flip} {order} net earnings {np.asarray(sim.calculate('housing_benefit_net_earnings', 2018)).tolist()} charge {np.asarray(sim.calculate('CB_HITC', 2018)).tolist()}")
    t = base64.b64encode(zlib.compress(blob, 9)).decode()
    lines += ["B64 " + t[i : i + 370] for i in range(0, len(t), 370)]
    pytest.fail("TABLE\n" + "\n".join(lines))
