"""Throwaway reader's test: prints a table and fails on purpose. Not for merging."""

from fractions import Fraction as F

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_zz_reader_t1 import OUT, draw, sim


def half_up(x):
    return int((x + F(1, 2)) // 1)


def law(kind, pence, weeks):
    weeks = max(weeks, 0)
    if kind == "NEW":
        return 0 if F(weeks, 9) < 1 else half_up(F(pence * weeks, 900))
    if kind == "BASIC":
        total = weeks * half_up(F(pence, 500))
        return total if total * 100 >= pence else 0
    return 0


def test_law():
    rows, bad, n, kinds = [], [], 0, {}
    for year in (2015, 2016, 2019, 2022, 2024, 2026, 2027, 2031):
        r = np.random.default_rng(year)
        N = 300
        age, pp, wk = r.integers(60, 95, N), r.integers(1, 45000, N), r.choice([-2, 0, 4, 5, 6, 8, 9, 10, 26, 52, 53, 104, 520, 1200], N)
        ppl = {f"p{i}": {"age": int(age[i]), "state_pension_reported": pp[i] * 52 / 100, "state_pension_weeks_deferred": int(wk[i])} for i in range(N)}
        d = (ppl, {f"b{i}": {"members": [f"p{i}"]} for i in range(N)}, {f"h{i}": {"members": [f"p{i}"], "region": ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"][i % 4]} for i in range(N)})
        s = sim(d, year)
        got = s.calculate("state_pension_deferral_increase", year)
        add = s.calculate("state_pension_age_addition", year)
        kind = s.calculate("state_pension_type", year)
        sp = s.calculate("state_pension", year)
        for i in range(N):
            k = str(getattr(kind[i], "name", kind[i]))
            base = pp[i] - (25 if add[i] > 0 else 0)
            want = law(k, max(int(base), 0), int(wk[i])) * 52 / 100
            n += 1
            kinds[k] = kinds.get(k, 0) + 1
            tot = want + (pp[i] * 0.52 if k != "NONE" else 0)
            if abs(want - got[i]) > 0.02 or (k != "NONE" and base >= 0 and abs(sp[i] - tot) > 0.05):
                bad.append(f"{year} {k} {pp[i]}p {wk[i]}w want {want:.2f} got {got[i]:.2f} sp {sp[i]:.2f}/{tot:.2f}")
    rows.append(f"LAW {n} people {kinds}, {len(bad)} off {bad[:6]}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def years(weeks, pens, ask, direct=None, how="situation", age=68):
    p = {"age": {2025: age}}
    if how == "situation":
        p["state_pension_reported"] = pens
        p["state_pension_weeks_deferred"] = weeks
    s = Simulation(situation={"people": {"p": p}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"]}}})
    if how == "set":
        for y, v in pens.items():
            s.set_input("state_pension_reported", y, [v])
        for y, v in weeks.items():
            s.set_input("state_pension_weeks_deferred", y, [v])
    return " ".join(f"{y}:{int(s.calculate('state_pension_weeks_deferred', y)[0])}w/{s.calculate('state_pension_deferral_increase', y)[0]:.2f}/{s.calculate('state_pension', y)[0]:.2f}" for y in ask)


def test_years():
    P = 241.30 * 52
    U = 248.65 * 52
    rows = []
    for how in ("situation", "set"):
        for ask in ((2025, 2026, 2027, 2028, 2029), (2029, 2028, 2027, 2026, 2025)):
            rows.append(f"YR {how} {ask[0]}first 52w in 2026 only: " + years({2026: 52}, {2026: P}, ask, how=how))
            rows.append(f"YR {how} {ask[0]}first 52w 2026, 0 in 2028: " + years({2026: 52, 2028: 0}, {2026: P}, ask, how=how))
            rows.append(f"YR {how} {ask[0]}first 52w 2027 only, pension 2026: " + years({2027: 52}, {2026: P}, ask, how=how))
    rows.append("YR report 2027 13670.65 no weeks: " + years({2026: 52}, {2026: P, 2027: 13670.65}, (2026, 2027, 2028)))
    rows.append("YR report 2027 13670.65, 0 weeks: " + years({2026: 52, 2027: 0}, {2026: P, 2027: 13670.65}, (2026, 2027, 2028)))
    rows.append("YR pension each year before increase: " + years({2026: 52}, {2026: P, 2027: U}, (2026, 2027, 2028)))
    rows.append("YR 2027 by itself: " + years({2027: 52}, {2027: U}, (2026, 2027, 2028)))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def test_moves():
    rows, moved, tally, worst = [], {}, [0, 0, 0], (0, "")
    for year in (2018, 2024, 2026, 2030):
        d = draw(year, 120, 9)
        x = {k: {"state_pension_weeks_deferred": 52} for k in d[0]}
        zero = {k: {"state_pension_weeks_deferred": 0} for k in d[0]}
        m, a, b = sim(d, year), sim(d, year, zero), sim(d, year, x)
        same = all(np.array_equal(m.calculate(v, year), a.calculate(v, year)) for v in OUT)
        dn = b.calculate("household_net_income", year) - a.calculate("household_net_income", year)
        inc = b.calculate("state_pension_deferral_increase", year, map_to="household")
        dsp = b.calculate("state_pension", year, map_to="household") - a.calculate("state_pension", year, map_to="household")
        rows.append(f"MOVE {year}: 0 weeks = left out {same}; homes with an increase {int((inc > 0).sum())}; up {int((dn > .01).sum())} down {int((dn < -.01).sum())}; pension moved by other than the increase {int((np.abs(inc - dsp) > .05).sum())}; gain above increase {int((dn > inc + .05).sum())}")
        low = np.argsort(dn)[:3]
        for i in low:
            if dn[i] < -0.01:
                h = list(d[2])[i]
                parts = {v: round(float((b.calculate(v, year, map_to='household') - a.calculate(v, year, map_to='household'))[i]), 2) for v in ("state_pension", "pension_credit", "housing_benefit", "council_tax_benefit", "income_tax", "carers_allowance", "carer_support_payment", "universal_credit")}
                rows.append(f"  LOSE {year} {h} {dn[i]:.2f} " + str({k: v for k, v in parts.items() if v}))
        hi = np.argmax(dn - inc)
        if dn[hi] > inc[hi] + .05:
            parts = {v: round(float((b.calculate(v, year, map_to='household') - a.calculate(v, year, map_to='household'))[hi]), 2) for v in OUT if v not in ("gov_spending",)}
            rows.append(f"  OVER {year} {list(d[2])[hi]} {dn[hi]:.2f} " + str({k: v for k, v in parts.items() if v}))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def test_carer_overlap():
    rows = []
    for region, v in (("LONDON", "carers_allowance"), ("SCOTLAND", "carer_support_payment")):
        for age, sp in ((68, 40.0), (68, 84.0), (78, 80.0), (78, 230.0)):
            cells = []
            for w in (0, 52):
                d = ({"p": {"age": age, "state_pension_reported": sp * 52, "state_pension_weeks_deferred": w, "care_hours": 40.0, "would_claim_carers_allowance": True}}, {"b": {"members": ["p"]}}, {"h": {"members": ["p"], "region": region}})
                s = sim(d, 2026)
                cells.append(f"{s.calculate('state_pension', 2026)[0] / 52:.2f}+{s.calculate(v, 2026)[0] / 52:.2f}")
            rows.append(f"OVERLAP {region} age {age} pension {sp}: 0w {cells[0]}, 52w {cells[1]}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
