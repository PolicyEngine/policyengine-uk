"""Throwaway comparison for the review of #3699. Not for merging."""

import datetime as dt
import json

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import *
from policyengine_uk.tests.test_best_start_foods_early_years import simulate
from policyengine_uk.utils.dates import grid_month, yyyymmdd_to_grid_months
from policyengine_uk.variables.household.demographic.country import Country

LINES = []


def print(*x):
    LINES.append(" ".join(map(str, x)))


NAME = "healthy_start_vouchers_in_income"


class healthy_start_vouchers_in_income(Variable):
    entity = Person
    definition_period = YEAR
    value_type = float

    def formula(person, period, parameters):
        return person("healthy_start_vouchers", period)

    def formula_2019(person, period, parameters):
        in_scotland = person.household("country", period) == Country.SCOTLAND
        best_start_foods = person.benunit.sum(
            person.benunit.members("best_start_foods", period)
        )
        vouchers = person("healthy_start_vouchers", period)
        p = parameters(period).gov.social_security_scotland.best_start_foods
        share_before = (
            yyyymmdd_to_grid_months(p.start_date) - grid_month(period.start.year, 4)
        ) / 12
        return where(
            in_scotland & (best_start_foods > 0), vouchers * share_before, vouchers
        )

    def formula_2020(person, period, parameters):
        in_scotland = person.household("country", period) == Country.SCOTLAND
        return where(in_scotland, 0, person("healthy_start_vouchers", period))


MainRule = healthy_start_vouchers_in_income


class Main(Reform):
    def apply(self):
        self.update_variable(MainRule)


START = dt.date(2019, 8, 12)


def birthday(b, n):
    return dt.date(b.year + n, b.month, min(b.day, 28))


def weekly(d, births, earnings, moved=True, stayed=False):
    """What the law gives for the week that starts on d."""
    if d + dt.timedelta(6) < START or stayed:
        if earnings > 408:
            return 0.0
        return sum(
            6.20 if d < birthday(b, 1) else 3.10
            for b in births
            if b <= d < birthday(b, 4)
        )
    limited = d < dt.date(2024, 2, 26)
    limit = 610 if d < dt.date(2021, 8, 1) else 625 if d < dt.date(2022, 4, 6) else 660 if d < dt.date(2023, 4, 6) else 726
    if limited and earnings > limit:
        return 0.0
    rate = 4.25 if d < dt.date(2021, 8, 1) else 4.5 if d < dt.date(2023, 4, 3) else 4.95
    total = 0.0
    for b in births:
        if b > d:
            continue
        if d < birthday(b, 1):
            total += 2 * rate
        elif d <= birthday(b, 3):
            total += rate
        elif moved and birthday(b, 2) <= START < birthday(b, 4) and d < birthday(b, 4):
            total += rate
    return total


def weeks(year):
    return [dt.date(year, 4, 6) + dt.timedelta(7 * k) for k in range(52)]


def as_int(d):
    return d.year * 10000 + d.month * 100 + d.day


def child(b, year):
    age = year - b.year - ((b.month, b.day) > (10, 6))
    return {"age": age, "date_of_birth": as_int(b)}


def both(year, fams, **k):
    out = []
    for reform in (Main, None):
        s = simulate(year, fams, reform=reform, **k)
        out.append([np.asarray(s.calculate(v, year, map_to="benunit"), float) for v in ("best_start_foods", NAME)])
    return out


def test_against_the_law():
    LINES.clear()
    lines = []
    for year in range(2019, 2024):
        rng = np.random.default_rng(77 + year)
        pick = lambda xs: xs[int(rng.integers(len(xs)))]
        fams, law, kind, info = [], [], [], []
        for i in range(400):
            births = []
            for _ in range(int(rng.integers(1, 4))):
                span = (dt.date(year, 10, 6) - dt.date(year - 4, 4, 7)).days
                births.append(dt.date(year, 10, 6) - dt.timedelta(int(rng.integers(0, span))))
            if rng.random() < 0.1:
                births.append(births[0])
            e = pick([0, 0, 0, 300, 408, 610, 625, 640, 660, 700, 726, 750])
            moved = bool(rng.random() < 0.5)
            w = [weekly(d, births, e, moved) for d in weeks(year)]
            total = sum(w)
            k = pick(["the year's award", "the year's award", "a week's award x 52", "half the award", "nothing", "vouchers to August only", "vouchers all year"])
            if k == "the year's award": r = total
            elif k == "a week's award x 52": r = 52 * w[int(rng.integers(52))]
            elif k == "half the award": r = total / 2
            elif k == "nothing": r = 0
            elif year > 2019: k, r = "the year's award", total
            elif k == "vouchers to August only": r = sum(w[:18])
            else:
                r = total = sum(weekly(d, births, e, stayed=True) for d in weeks(year))
            split = rng.random() < 0.3
            adults = [{"age": 29, "healthy_start_vouchers": r * (0.3 if split else 1)}]
            if split: adults.append({"age": 31, "healthy_start_vouchers": r * 0.7})
            fams.append(([*adults, *[child(b, year) for b in births]], {"universal_credit": 3000, "uc_earned_income_before_work_allowance": e * 12}))
            law.append(total); kind.append(k); info.append(([str(b) for b in births], e, moved, round(r, 2)))
        (b0, k0), (b1, k1) = both(year, fams)
        assert np.array_equal(b0, b1)
        law, m, n = np.array(law), b0 + k0, b1 + k1
        d = np.abs(n - law) - np.abs(m - law)
        for k in sorted(set(kind)):
            on = np.array([x == k for x in kind])
            worst = int(np.argmax(np.where(on, d, -1e9)))
            lines.append(f"{year} {k}: n {on.sum()} nearer {(on & (d < -0.01)).sum()} further {(on & (d > 0.01)).sum()} same {(on & (np.abs(d) <= 0.01)).sum()} | mean error main {np.abs(m - law)[on].mean():.2f} repair {np.abs(n - law)[on].mean():.2f} | worst {d[worst]:.2f} {info[worst]} law {law[worst]:.2f} main {m[worst]:.2f} repair {n[worst]:.2f}")
    print("\n".join(lines))
    pytest.fail("\n".join(LINES), pytrace=False)


def test_named_households():
    LINES.clear()
    uc = {"universal_credit": 3000}
    T = lambda y, m, d: dt.date(y, m, d)
    rows = [
        ("issue 153", 2020, [T(2016, 12, 14)], 0, 153),
        ("toddler 161.20 = 52 x 3.10", 2019, [T(2018, 4, 6)], 0, 161.20),
        ("toddler 55.80", 2019, [T(2018, 4, 6)], 0, 55.80),
        ("toddler 221 = 52 x 4.25", 2019, [T(2018, 4, 6)], 0, 221),
        ("baby 322.40 = 52 x 6.20", 2019, [T(2019, 4, 6)], 0, 322.40),
        ("three on 6 Oct, 234", 2022, [T(2019, 10, 6)], 0, 234),
        ("three on 6 Oct, 117", 2022, [T(2019, 10, 6)], 0, 117),
        ("one on 6 Oct, 468", 2022, [T(2021, 10, 6)], 0, 468),
        ("three on 13 Aug 2019, 55.80", 2019, [T(2016, 8, 13)], 0, 55.80),
        ("row 2019 255", 2019, [T(2019, 9, 9)], 0, 255),
        ("row 2019 200.30", 2019, [T(2018, 4, 6)], 0, 200.30),
        ("row 2020 663", 2020, [T(2020, 4, 6), T(2018, 10, 6)], 650, 663),
        ("row 2021 472.5", 2021, [T(2021, 4, 6), T(2019, 10, 6)], 625, 472.5),
        ("row 2021 787.5", 2021, [T(2021, 4, 6), T(2021, 4, 6), T(2019, 10, 6)], 625, 787.5),
        ("row 2023 24.75", 2023, [T(2021, 3, 28)], 750, 24.75),
        ("2024 500", 2024, [T(2023, 4, 6)], 0, 700),
    ]
    for label, year, births, e, r in rows:
        fams = [([{"age": 29, "healthy_start_vouchers": r}, *[child(b, year) for b in births]], {**uc, "uc_earned_income_before_work_allowance": e * 12})]
        (b0, k0), (b1, k1) = both(year, fams)
        w = [weekly(d, births, e) for d in weeks(year)]
        print(f"{label} | main {b0[0]:.2f} + {k0[0]:.2f} = {b0[0] + k0[0]:.2f} | repair {b1[0]:.2f} + {k1[0]:.2f} = {b1[0] + k1[0]:.2f} | law {sum(w):.2f}")
    pytest.fail("\n".join(LINES), pytrace=False)


def test_limits_and_odd_reports():
    LINES.clear()
    # Reports a step either side of the model's own figure, nil, negative,
    # held by a child, and by a couple of whom one enters a negative.
    fams, year = [], 2022
    kid = {"age": 1.5}
    on = {"universal_credit": 3000}
    base = float(simulate(year, [([{"age": 30}, kid], on)]).calculate("best_start_foods", year).sum())
    for r in (np.nextafter(np.float32(base), np.float32(0)), base, np.nextafter(np.float32(base), np.float32(1e9)), 0, -50, 1e-3, 1e6):
        fams.append(([{"age": 30, "healthy_start_vouchers": float(r)}, kid], on))
    fams.append(([{"age": 30}, {**kid, "healthy_start_vouchers": 300.0}], on))
    fams.append(([{"age": 30, "healthy_start_vouchers": -50.0}, {"age": 30, "healthy_start_vouchers": 400.0}, kid], on))
    fams.append(([{"age": 30, "healthy_start_vouchers": 300.0}, kid], {**on, "uc_earned_income_before_work_allowance": 660 * 12}))
    fams.append(([{"age": 30, "healthy_start_vouchers": 300.0}, kid], {**on, "uc_earned_income_before_work_allowance": 660 * 12 + 1}))
    (b0, k0), (b1, k1) = both(year, fams)
    print("base", base)
    print("bsf   ", b1.round(3).tolist()); print("main  ", k0.round(4).tolist()); print("repair", k1.round(4).tolist())
    alone = [both(year, [f])[1][1][0] for f in fams]
    np.testing.assert_allclose(alone, k1, atol=1e-3)
    together = both(year, fams, together=True)[1][1]
    np.testing.assert_allclose(together, k1, atol=1e-3)
    assert np.isfinite(k1).all()
    pytest.fail("\n".join(LINES), pytrace=False)


@pytest.mark.parametrize("half", [0, 1])
def test_whole_homes(half):
    LINES.clear()
    REGIONS = ["SCOTLAND", "SCOTLAND", "LONDON", "WALES", "NORTHERN_IRELAND", "NORTH_WEST"]
    seen = moved = scottish = 0; lost = []; out = []; biggest = (0,)
    for year in range(2015 + 8 * half, 2023 + 8 * half):
        rng = np.random.default_rng(5000 + year)
        pick = lambda xs: xs[int(rng.integers(len(xs)))]
        P, B, H, meta = {}, {}, {}, []
        for h in range(50):
            region = pick(REGIONS); names = []; pay = lambda: float(pick([0, 0, 4000, 7320, 12000, 26000, 60000, 130000]))
            shape = pick([(1, 1), (2, 2), (2, 0), (1, 3), (2, 1, "gran"), (2, 0, "grown"), (2, 2, "second"), (1, 0)])
            old = shape == (2, 0) and rng.random() < 0.6
            def adult(age):
                a = {"age": age, "employment_income": 0.0 if old else pay()}
                if old: a["state_pension_reported"] = 9000.0; a["private_pension_income"] = float(pick([0, 3000, 20000]))
                if rng.random() < 0.25: a["self_employment_income"] = float(pick([-6000, -500, 8000]))
                if rng.random() < 0.3: a["savings_interest_income"] = float(pick([50, 900, 6000]))
                if rng.random() < 0.4: a["healthy_start_vouchers"] = float(pick([10, 55.8, 161.2, 234, 663, 900]))
                return a
            units = [[adult(int(rng.integers(67, 90)) if old else int(rng.integers(17, 50))) for _ in range(shape[0])] + [{"age": int(rng.integers(0, 6)) + float(pick([0, 0.5, 0.25]))} for _ in range(shape[1])]]
            if len(shape) == 3:
                if shape[2] == "gran": units.append([adult(75)])
                if shape[2] == "grown": units.append([adult(21), {"age": 0.5}])
                if shape[2] == "second": units.append([adult(33), {"age": 2.5}])
            for f, unit in enumerate(units):
                key = f"h{h}f{f}"; mem = []
                for i, m in enumerate(unit):
                    P[f"{key}p{i}"] = {a: {year: v} for a, v in m.items()}; mem.append(f"{key}p{i}")
                B[key] = {"members": mem, "would_claim_uc": {year: bool(rng.random() < 0.7)}}
                names += mem; meta.append((h, region, sum(m.get("healthy_start_vouchers", 0) for m in unit), shape))
            H[f"h{h}"] = {"members": names, "region": {year: region}, "rent": {year: float(pick([0, 5000, 9000]))}, "tenure_type": {year: pick(["RENT_PRIVATELY", "RENT_FROM_COUNCIL"])}, "savings": {year: float(pick([0, 7000, 17000]))}}
        known = Simulation(situation={"people": {"a": {"age": {2022: 30}}}}).tax_benefit_system.variables
        for table in (P, B, H):
            for u in table.values():
                for k in [k for k in u if k != "members" and k not in known]: del u[k]; lost.append(k)
        sit = dict(people=P, benunits=B, households=H)
        a, b = Simulation(situation=sit, reform=Main), Simulation(situation=sit)
        g = lambda s, v, e: np.asarray(s.calculate(v, year, map_to=e), float)
        ka, kb, bsf = g(a, NAME, "benunit"), g(b, NAME, "benunit"), g(b, "best_start_foods", "benunit")
        dh = np.zeros(50)
        for i, (h, region, r, shape) in enumerate(meta):
            d = kb[i] - ka[i]; dh[h] += d; seen += 1; scope = region == "SCOTLAND" and r > 0 and 2019 <= year <= 2023; scottish += scope
            if abs(d) > 1e-6:
                moved += 1
                if not scope: out.append((year, meta[i], d))
                if d < biggest[0]: biggest = (round(d, 2), year, r, round(bsf[i], 2), shape)
            if region == "SCOTLAND" and 2019 <= year <= 2023: assert abs(bsf[i] + kb[i] - max(bsf[i], r)) < 0.01
        for v in ("household_net_income", "household_benefits", "gov_spending"):
            np.testing.assert_allclose(g(b, v, "household") - g(a, v, "household"), dh, atol=0.05)
        np.testing.assert_allclose(g(b, "income_tax", "household"), g(a, "income_tax", "household"), atol=1e-3)
        np.testing.assert_allclose(g(b, "universal_credit", "household"), g(a, "universal_credit", "household"), atol=1e-3)
    print("families", seen, "in scope", scottish, "moved", moved, "outside scope", out[:3], "largest fall", biggest, "inputs dropped", sorted(set(lost)))
    pytest.fail("\n".join(LINES), pytrace=False)
