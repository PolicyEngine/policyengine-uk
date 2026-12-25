"""Throwaway check: drawn, made-up households."""

import hashlib
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation, parameters
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.system import system

PAY = "ni_pip_supplementary_payment"
WK = "ni_pip_supplementary_payment_weeks"
DLA = "pre_transfer_dla_weekly"
AWARD = "pip_at_reassessment_weekly"
NATIONS = ["NORTHERN_IRELAND", "LONDON", "WALES", "SCOTLAND"]
TOTALS = [
    "household_benefits",
    "gov_spending",
    "household_net_income",
    "hbai_benefits",
    "hbai_household_net_income",
]
OLD = ["pre_budget_change_household_benefits", "pre_budget_change_household_net_income"]
OTHER = [
    "household_tax",
    "income_tax",
    "national_insurance",
    "universal_credit",
    "housing_benefit",
    "pension_credit",
    "income_support",
    "esa_income",
    "council_tax_benefit",
    "child_tax_credit",
    "working_tax_credit",
    "child_benefit",
    "pip",
    "carers_allowance",
]
CARE, MOB = [0, 2920, 7390, 11040], [0, 2920, 7705]
PCARE = [0, 7390, 11040]
new = pytest.mark.skipif(PAY not in system.variables, reason="main")
fixed = new


def draw(seed, year, homes=14, ni_only=False):
    rng = np.random.default_rng(seed)
    people, units, houses = {}, {}, {}
    for h in range(homes):
        nation = NATIONS[0] if ni_only else NATIONS[h % 4]
        members = []
        for u in range(int(rng.integers(1, 3))):
            adults, kids = int(rng.integers(1, 3)), int(rng.integers(0, 3))
            names = []
            for a in range(adults + kids):
                name = f"p{h}_{u}_{a}"
                names.append(name)
                p = {"age": {year: int(rng.integers(20, 85) if a < adults else rng.integers(0, 16))}}
                if a < adults:
                    if rng.random() < 0.6:
                        p["employment_income"] = {year: float(np.round(rng.uniform(0, 60000), 2))}
                    if rng.random() < 0.2:
                        p["self_employment_income"] = {year: float(np.round(rng.uniform(-5000, 30000), 2))}
                    if rng.random() < 0.5:
                        p["pip"] = {year: float(52 * (rng.choice(PCARE) + rng.choice(MOB)) / 100)}
                people[name] = p
            key = f"b{h}_{u}"
            units[key] = {"members": names, "would_claim_uc": {year: bool(rng.random() < 0.7)}}
            members += names
        houses[f"h{h}"] = {
            "members": members,
            "region": {year: nation},
            "rent": {year: float(rng.integers(0, 12) * 1000)},
            "council_tax": {year: float(rng.integers(500, 2500))},
            "savings": {year: float(rng.integers(0, 20000))},
        }
    return rng, people, units, houses


def make(people, units, houses, **kw):
    return Simulation(situation={"people": people, "benunits": units, "households": houses}, **kw)


EXPECTED = {2028: 'a24d1e6648f0db5d 13871771.55', 2018: 'bc3d7eda0625a122 14976786.09', 2020: '787982114c7c44dd 13017439.03', 2025: '90f512d82187364b 14151492.97', 2022: '2e446fd8cb10c13d 13797489.01', 2015: '85119d6a0b83a948 13692422.27', 2026: '3e1173ba176c8f75 13702775.84', 2016: '58bc3efd9e5c7bb5 11235207.90', 2023: 'a7241667dfad84ed 15108061.40', 2021: '7a5b264dd9246e4d 14320466.76', 2027: '5fc8c546679c96fd 15071862.44', 2017: '4b1b715be7fff990 12825216.39', 2019: '49fae5a2090c0e29 12369516.85', 2024: '2b4b1ce934cad063 15423258.68'}


@pytest.mark.parametrize("year", range(2015, 2029))
def test_digest(year):
    h = hashlib.sha256()
    total = 0
    for seed in range(4):
        _, p, u, s = draw(1000 * year + seed, year)
        sim = make(p, u, s)
        for name in TOTALS + OLD + OTHER:
            v = np.asarray(sim.calculate(name, year))
            h.update(v.tobytes())
            total += float(np.abs(v).sum())
        for name in ("household_net_income", OLD[0]):
            h.update(np.asarray(sim.calculate(name, year + 1)).tobytes())
    got = f"{h.hexdigest()[:16]} {total:.2f}"
    assert got == EXPECTED.get(year), f"DIGEST {year} {got}"


def span(first, last):
    """Days of a tax year that the scheme pays for, and weekly dates they hold."""

    def days(year):
        out = 0
        for a, b in ((date(2016, 7, 20), date(2020, 3, 30)), (date(2022, 2, 1), date(2028, 3, 31))):
            lo = max(a, first, date(year, 4, 6))
            hi = min(b, last, date(year + 1, 4, 5))
            out += max(0, (hi - lo).days + 1)
        return out

    return days


HOLDS = {y: -(-span(date(2000, 1, 1), date(2100, 1, 1))(y) // 7) for y in range(2010, 2040)}


def law(entered, dla, award, ni):
    """Pence due by tax year: regulations 8, 10 and 11, whole numbers only."""
    loss = dla - award
    weekly = loss * 3 // 4 if ni and award > 0 and loss >= 1000 else 0
    out, used, first = {}, 0, None
    for y in sorted(entered):
        n = min(max(int(entered[y]), 0), HOLDS[y])
        if n and first is None:
            first = y
        if first is not None and y > first + 1:
            n = 0
        n = min(n, 53 - used)
        used += n
        out[y] = weekly * n
    return out


def person_weeks(rng, kind):
    if kind == 0:  # any numbers at all
        ys = rng.choice(range(2015, 2030), int(rng.integers(1, 5)), replace=False)
        return {int(y): int(rng.choice([-3, 0, 1, 5, 10, 11, 26, 27, 38, 43, 52, 53, 54, 99])) for y in ys}
    start = date(2016, 7, 20) + timedelta(days=int(rng.integers(0, 4270)))
    days = span(start, start.replace(year=start.year + 1, day=min(start.day, 28)))
    f = (lambda n: n // 7) if kind == 1 else (lambda n: -(-n // 7))
    return {y: f(days(y)) for y in range(start.year - 1, start.year + 2) if days(y)}


def table_people(rng, n):
    out = []
    for i in range(n):
        dla = int(rng.choice(CARE) + rng.choice(MOB))
        award = int(rng.choice(PCARE) + rng.choice(MOB))
        if rng.random() < 0.2:
            award = max(0, dla - int(rng.choice([999, 1000, 1001, 1003])))
        out.append((person_weeks(rng, i % 3), dla, award, i % 5 != 4))
    return out


def build(people, way, cls=Simulation, floats=False):
    ys = sorted({y for w, *_ in people for y in w}) or [2025]
    first, n = 2015, len(people)
    ids = list(range(n))
    region = [NATIONS[0] if q[3] else NATIONS[1 + i % 3] for i, q in enumerate(people)]
    if way == "frame":
        person = pd.DataFrame(
            {"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": 40,
             DLA: [q[1] / 100 for q in people], AWARD: [q[2] / 100 for q in people],
             WK: [q[0].get(first, 0) for q in people]}
        )
        hh = pd.DataFrame({"household_id": ids, "household_weight": 1.0, "region": region,
                           "tenure_type": "OWNED_OUTRIGHT", "rent": 0.0, "council_tax": 0.0})
        data = extend_single_year_dataset(
            UKSingleYearDataset(person=person, benunit=pd.DataFrame({"benunit_id": ids}), household=hh, fiscal_year=first),
            parameters)
        for y in ys:
            if y in data.years and y != first:
                col = np.array([q[0].get(y, 0) for q in people])
                data[y].person[WK] = col.astype(float) if floats else col
        return cls(dataset=data)
    p = {f"p{i}": {"age": {first: 40}, DLA: {first: q[1] / 100}, AWARD: {first: q[2] / 100}} for i, q in enumerate(people)}
    if way == "situation":
        for i, q in enumerate(people):
            p[f"p{i}"][WK] = dict(q[0])
    sim = cls(situation={
        "people": p,
        "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in ids},
        "households": {f"h{i}": {"members": [f"p{i}"], "region": {first: region[i]}} for i in ids}})
    if way == "set_input":
        for y in ys:
            sim.set_input(WK, y, np.array([q[0].get(y, 0) for q in people]))
    return sim


def check(sim, people, years):
    bad = []
    got = {y: np.asarray(sim.calculate(PAY, y)) for y in years}
    paid = 0
    for i, (w, dla, award, ni) in enumerate(people):
        due = law({**{y: 0 for y in range(2015, 2031)}, **w}, dla, award, ni)
        for y in years:
            paid += due[y] > 0
            if abs(float(got[y][i]) * 100 - due[y]) > 0.05:
                bad.append((w, dla, award, ni, y, float(got[y][i]), due[y] / 100))
    assert not bad, f"{len(bad)} off, first {bad[:3]}"
    assert paid > 50, paid


@fixed
@pytest.mark.parametrize("seed", range(3))
@pytest.mark.parametrize("way", ["situation", "set_input", "frame"])
def test_law(seed, way):
    rng = np.random.default_rng(seed)
    people = table_people(rng, 400)
    years = list(range(2015, 2031))
    rng.shuffle(years)
    check(build(people, way), people, years)


@fixed
def test_micro_and_floats():
    people = table_people(np.random.default_rng(77), 300)
    sim = build(people, "frame", cls=Microsimulation, floats=True)
    years = range(2015, 2031)
    bad = []
    for y in years:
        got = np.asarray(sim.calculate(PAY, y).values)
        for i, (w, dla, award, ni) in enumerate(people):
            due = law({**{k: 0 for k in years}, **w}, dla, award, ni)[y]
            if abs(got[i] * 100 - due) > 0.05:
                bad.append((w, y, got[i], due))
    assert not bad, f"{len(bad)} {bad[:3]}"


@fixed
def test_real_awards_by_the_day():
    rng = np.random.default_rng(5)
    for kind in (1, 2):
        people, exact = [], []
        for _ in range(500):
            start = date(2016, 7, 20) + timedelta(days=int(rng.integers(0, 4270)))
            end = start.replace(year=start.year + 1, day=min(start.day, 28))
            days = span(start, end)
            f = (lambda n: n // 7) if kind == 1 else (lambda n: -(-n // 7))
            people.append(({y: f(days(y)) for y in range(start.year - 1, start.year + 2)}, 10000, 8000, True))
            exact.append({y: days(y) / 7 for y in range(2015, 2030)})
        sim = build(people, "set_input")
        for y in range(2015, 2030):
            weeks = np.asarray(sim.calculate(PAY, y)) / 15
            gap = weeks - np.array([e[y] for e in exact])
            assert np.abs(gap).max() < 1.001, (kind, y, gap.min(), gap.max())


@fixed
@pytest.mark.parametrize("year", range(2015, 2029))
def test_only_totals_move(year):
    payees = 0
    for seed in range(4):
        rng, p, u, s = draw(50 + seed * 100 + year, year, homes=12, ni_only=seed % 2 == 0)
        with_ = {k: dict(v) for k, v in p.items()}
        for k in with_:
            if rng.random() < 0.6:
                pip = p[k].get("pip", {year: 0})[year] / 52
                with_[k][DLA] = {year: float(pip + rng.choice([9.99, 10, 40.35, 57.45]))}
                with_[k][WK] = {year: int(rng.integers(1, 54))}
        a, b = make(p, u, s), make(with_, u, s)
        for y in (year, year + 1):
            paid = np.asarray(b.calculate(PAY, y, map_to="household"))
            payees += int((paid > 0).sum()) if y == year else 0
            if y > year:
                assert not paid.any()
            for name in TOTALS + OLD:
                gain = np.asarray(b.calculate(name, y)) - np.asarray(a.calculate(name, y))
                np.testing.assert_allclose(gain, paid, atol=0.02, err_msg=f"{name} {y}")
            for name in OTHER:
                np.testing.assert_array_equal(a.calculate(name, y), b.calculate(name, y), err_msg=name)
    assert payees >= 4 or not HOLDS[year], payees


@fixed
def test_reform_after_calculation_and_branches():
    people = table_people(np.random.default_rng(9), 200)
    years = range(2016, 2030)
    sim = build(people, "situation")
    check(sim, people, years)
    sim.apply_parameter_changes({"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2025-01-01": 0}})
    check(sim, people, years)
    branch = sim.get_branch("b", clone_system=True)
    check(branch, people, years)
    check(sim.clone(), people, years)
    check(Simulation(dataset=build(people, "frame").to_input_dataframe()), people, years)


@fixed
def test_api_style_nulls():
    sim = Simulation(situation={
        "people": {"a": {"age": {"2025": 40}, DLA: {"2025": 139.75}, "pip": {"2025": 4279.6},
                         WK: {"2025": 26}, PAY: {"2025": None, "2026": None, "2027": None}},
                   "b": {"age": {"2025": 40}}},
        "benunits": {"u": {"members": ["a", "b"]}},
        "households": {"h": {"members": ["a", "b"], "region": {"2025": "NORTHERN_IRELAND"}}}})
    assert [np.round(sim.calculate(PAY, y).astype(float), 2).tolist() for y in (2024, 2025, 2026, 2027)] == [
        [0, 0], [1120.08, 0], [0, 0], [0, 0]]
