"""Throwaway: Winter Heating Payment under the changed and the unchanged rule."""

import hashlib
from collections import Counter
from itertools import product

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.system import system

FROZEN = {"gov.contrib.policyengine.disable_simulated_benefits": True}
W = "winter_heating_payment"
YS = (2023, 2024, 2025)


def say(lines):
    out = " || ".join(str(line) for line in lines)
    raise AssertionError("\n".join(out[i : i + 330] for i in range(0, len(out), 330)))


def space():
    f = list(system.variables[W].formulas.values())[0].__globals__
    return f if "holds_couple_esa_award" in f else None


def unchanged(benunit, period):
    return benunit.members("is_claimant_or_partner", period)


def build(families, years, reform, common=None):
    """families: [(household facts, [one dict of lists or values per person])]"""
    frames = []
    for i, year in enumerate(years):
        people, homes = [], []
        for n, (home, members) in enumerate(families, start=1):
            homes.append({"household_id": n, **home})
            for j, m in enumerate(members):
                row = {k: (v[i] if isinstance(v, list) else v) for k, v in m.items()}
                people.append(
                    {
                        "person_id": 10 * n + j,
                        "person_benunit_id": n,
                        "person_household_id": n,
                        "current_education": "NOT_IN_EDUCATION",
                        **row,
                    }
                )
        units = {"benunit_id": range(1, len(families) + 1), **(common or {})}
        frames.append(
            UKSingleYearDataset(
                person=pd.DataFrame(people),
                benunit=pd.DataFrame(units),
                household=pd.DataFrame(homes),
                fiscal_year=year,
            )
        )
    return Simulation(dataset=UKMultiYearDataset(datasets=frames), reform=reform)


WORK = ("none", "Y20", "E20", "Y25carer")


@pytest.mark.parametrize("uc", [False, True])
@pytest.mark.parametrize("reform", [None, FROZEN])
@pytest.mark.parametrize("entered", ["component", "assumed"])
def test_grid(uc, reform, entered, monkeypatch):
    couples = [[1, 1, 1], [0, 1, 1], [1, 0, 0]]
    comps = [(1, 0), (0, 1), (1, 1), (0, 0)] if entered == "component" else [None]
    cases = list(product(product((0, 1), repeat=6), comps, WORK, couples))
    families = []
    for reps, comp, work, couple in cases:
        young = {
            "age": 42,
            "is_claimant_or_partner": [bool(c) for c in couple],
            "esa_income_reported": [4_000.0 * r for r in reps[:3]],
            "weekly_hours": [0.0]
            + [{"Y20": 20.0, "Y25carer": 25.0}.get(work, 0.0)] * 2,
            "is_carer_for_benefits": work == "Y25carer",
        }
        elder = {
            "age": 45,
            "is_claimant_or_partner": True,
            "esa_income_reported": [4_000.0 * r for r in reps[3:]],
            "weekly_hours": [0.0] + [20.0 if work == "E20" else 0.0] * 2,
            "is_carer_for_benefits": False,
        }
        for m in (young, elder):
            m["employment_income"] = [520.0 * h for h in m["weekly_hours"]]
        if comp:
            young["esa_includes_support_component"] = bool(comp[0])
            elder["esa_includes_support_component"] = bool(comp[1])
        families.append(({"region": "SCOTLAND"}, [young, elder]))
    common = {"would_claim_uc": uc}
    sim = build(families, YS, reform, common)
    new = {y: np.asarray(sim.calculate(W, y)) > 0 for y in YS}
    award = {
        y: np.asarray(sim.calculate("claimant_or_partner_esa_income", y)) for y in YS
    }
    if space() is not None:
        monkeypatch.setitem(space(), "holds_couple_esa_award", unchanged)
    sim = build(families, YS, reform, common)
    old = {y: np.asarray(sim.calculate(W, y)) > 0 for y in YS}
    lines = [f"GRID uc={uc} reform={reform is not None} {entered}"]
    sha = hashlib.sha1(b"".join(np.packbits(old[y]).tobytes() for y in YS)).hexdigest()
    lines.append(f"unchanged-rule digest {sha[:16]}")
    for i, y in enumerate(YS):
        count, worse, better = Counter(), Counter(), Counter()
        for n, (reps, comp, work, couple) in enumerate(cases):
            at = 0 if reform else i
            holders = [reps[at] and couple[i], reps[3 + at]]
            if all(holders) and i > 0 and work in ("Y20", "E20"):
                holders[0 if work == "Y20" else 1] = 0
            elif all(holders) and i > 0 and work == "Y25carer":
                holders[0] = 0
            pays = any(
                h and (comp is None or c) for h, c in zip(holders, comp or (0, 0))
            )
            right = bool(award[y][n] > 0 and pays)
            count["award"] += bool(award[y][n] > 0)
            count["due"] += right
            for tag, got in (("old", old[y][n]), ("new", new[y][n])):
                count[f"{tag} wrongly paid"] += bool(got and not right)
                count[f"{tag} wrongly nil"] += bool(right and not got)
            count["gain"] += bool(new[y][n] and not old[y][n])
            count["lose"] += bool(old[y][n] and not new[y][n])
            key = (
                f"base Y{reps[0]}E{reps[3]} now Y{reps[i]}E{reps[3 + i]} "
                f"comp {comp} {'joined' if couple[0] < couple[i] else 'left' if couple[0] > couple[i] else 'same'}"
            )
            if old[y][n] == right and new[y][n] != right:
                worse[key + f" {work}"] += 1
            if new[y][n] == right and old[y][n] != right:
                better[key] += 1
        lines.append(
            f"{y} {dict(count)} better {sum(better.values())} worse {sum(worse.values())}"
        )
        short = Counter()
        for k, v in worse.items():
            short[" ".join(k.split()[:-1])] += v
        lines.append(f"worse: {dict(short)}")
    say(lines)


def every_variable(sim, year):
    values, errors = {}, {}
    for name in sorted(sim.tax_benefit_system.variables):
        try:
            values[name] = np.asarray(sim.calculate(name, year))
        except Exception as error:
            errors[name] = f"{type(error).__name__}: {str(error)[:60]}"
    return values, errors


def drawn(n, years, seed):
    r = np.random.default_rng(seed)
    regions = [
        "SCOTLAND",
        "SCOTLAND",
        "NORTH_EAST",
        "WALES",
        "NORTHERN_IRELAND",
        "LONDON",
    ]

    def some(p, low, high):
        first = float(r.integers(low, high)) if r.random() < p else 0.0
        kind = r.integers(4)
        other = float(r.integers(low, high)) if r.random() < p else 0.0
        return [first] + [first if kind < 2 else 0.0 if kind == 2 else other] * (
            len(years) - 1
        )

    families = []
    for _ in range(n):
        members = []
        size = 2 if r.random() < 0.8 else 1
        for j in range(size + (r.random() < 0.25)):
            couple = j < size
            hours = [float(r.choice([0, 0, 0, 10, 20, 30])) for _ in years]
            old = r.random() < 0.15
            members.append(
                {
                    "age": int(r.integers(64, 80) if old else r.integers(18, 66)),
                    "gender": str(r.choice(["MALE", "FEMALE"])),
                    "is_claimant_or_partner": couple,
                    "esa_income_reported": some(0.5, 500, 9_000),
                    "esa_contrib_reported": some(0.15, 500, 5_000),
                    "jsa_income_reported": some(0.1, 500, 5_000),
                    "income_support_reported": some(0.1, 500, 5_000),
                    "pension_credit_reported": some(0.3 if old else 0.0, 500, 5_000),
                    "housing_benefit_reported": some(0.2, 500, 6_000),
                    "state_pension_reported": some(0.8 if old else 0.0, 4_000, 11_000),
                    "carers_allowance_reported": some(0.1, 3_000, 4_000),
                    "weekly_hours": hours,
                    "employment_income": [620.0 * h for h in hours],
                    "is_carer_for_benefits": bool(r.random() < 0.15),
                    "is_disabled_for_benefits": bool(r.random() < 0.2),
                    "esa_income_appointee_saving": bool(r.random() < 0.4),
                    "esa_includes_support_component": bool(r.random() < 0.5),
                    "savings_interest_income": float(r.integers(0, 300)),
                }
            )
        for _k in range(int(r.choice([0, 0, 0, 1, 2]))):
            members.append(
                {
                    **{k: 0.0 for k in members[0] if k.endswith("_reported")},
                    "age": int(r.integers(0, 16)),
                    "gender": "FEMALE",
                    "is_claimant_or_partner": False,
                    "weekly_hours": 0.0,
                    "employment_income": 0.0,
                    "savings_interest_income": 0.0,
                    "is_carer_for_benefits": False,
                    "is_disabled_for_benefits": False,
                    "esa_income_appointee_saving": False,
                    "esa_includes_support_component": False,
                }
            )
        home = {
            "region": str(r.choice(regions)),
            "tenure_type": str(
                r.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"])
            ),
            "council_tax": 1_500.0,
        }
        home["rent"] = 0.0 if home["tenure_type"] == "OWNED_OUTRIGHT" else 7_000.0
        families.append((home, members))
    common = {"would_claim_uc": r.random(n) < 0.4}
    return families, common


@pytest.mark.parametrize("year", [2024, 2025, 2026])
@pytest.mark.parametrize("reform", [None, FROZEN])
def test_every_variable(year, reform, monkeypatch):
    years = (2024, 2025, 2026)
    families, common = drawn(600, years, 3267)
    sim = build(families, years, reform, common)
    new, errors = every_variable(sim, year)
    fixed = build(families, years, reform, common)
    fixed.set_input(W, year, np.zeros(len(families)))
    zero, _ = every_variable(fixed, year)
    digests = []
    names = [name for name in sorted(zero)]
    for i in range(0, len(names), 60):
        h = hashlib.sha1()
        for name in names[i : i + 60]:
            v = zero[name]
            h.update(
                name.encode() + (v.astype(str) if v.dtype.kind in "OU" else v).tobytes()
            )
        digests.append(h.hexdigest()[:4])
    if space() is not None:
        monkeypatch.setitem(space(), "holds_couple_esa_award", unchanged)
    old, _ = every_variable(build(families, years, reform, common), year)
    given = build(families, years, reform, common)
    given.set_input(W, year, new[W])
    same, _ = every_variable(given, year)

    def moved(a, b):
        return [k for k in a if k in b and not np.array_equal(a[k], b[k])]

    lines = [
        f"ALL {year} reform={reform is not None}: {len(new)} variables, errors {dict(list(errors.items())[:4])}",
        f"payment gains {(new[W] > old[W]).sum()} loses {(new[W] < old[W]).sum()} paid {(new[W] > 0).sum()}",
        f"moved with the rule: {moved(new, old)}",
        f"moved once the payment is given: {moved(new, same)}",
        f"payment nil: {len(names)} variables, digests {' '.join(digests)}",
    ]
    say(lines)


READ = [
    "claimant_or_partner_esa_income",
    "is_on_income_related_esa",
    "has_own_esa_award",
    "esa_includes_support_component",
    "is_housing_benefit_benefit_cap_exempt_specified_benefit",
    "is_uc_benefit_cap_exempt_specified_benefit",
    "esa_income_payable_share",
    "cold_weather_payment",
    W,
]


def show(label, sim, year, names=READ):
    found = []
    for name in names:
        if name in system.variables:
            v = np.asarray(sim.calculate(name, year)).astype(float).round(2).tolist()
            found.append(f"{name[:34]}={v}")
    return f"{label} {year}: " + " ".join(found)


def pair(young, elder, comp, young_more=None, elder_more=None, n=3):
    def one(age, reports, has, more):
        m = {
            "age": age,
            "is_claimant_or_partner": True,
            "esa_income_reported": [4_000.0 * x for x in reports],
            "weekly_hours": 0.0,
            "employment_income": 0.0,
            "esa_income_appointee_saving": False,
        }
        if comp is not None:
            m["esa_includes_support_component"] = has
        m.update(more or {})
        return m

    return [
        one(42, young, comp == "Y", young_more),
        one(45, elder, comp == "E", elder_more),
    ]


def home(region):
    h = {"region": region}
    if "cold_weather_payment_periods" in system.variables:
        h["cold_weather_payment_periods"] = 1.0
    return h


@pytest.mark.parametrize("rule", ["here", "unchanged"])
def test_households(rule, monkeypatch):
    if rule == "unchanged":
        if space() is None:
            pytest.skip("main")
        monkeypatch.setitem(space(), "holds_couple_esa_award", unchanged)
    common = {"would_claim_uc": False}
    lines = [f"HOMES {rule}"]
    # 1: reported in 2015, by nobody in 2016, and no later data
    for reform in (FROZEN, None):
        sim = build(
            [(home("SCOTLAND"), pair([1, 0], [0, 0], "Y"))],
            (2015, 2016),
            reform,
            common,
        )
        for y in (2024, 2025, 2026):
            lines.append(show(f"ONE reform={reform is not None}", sim, y))
    # 1b: reported in 2015 and still in 2016, then after the ten years
    sim = build(
        [(home("SCOTLAND"), pair([1, 0], [0, 1], "Y"))], (2015, 2016), FROZEN, common
    )
    for y in (2024, 2025):
        lines.append(show("ONE-then-elder", sim, y))
    # 2: both in 2024, the elder alone later, the younger works 20 hours
    works = {
        "weekly_hours": [0.0, 20.0, 20.0],
        "employment_income": [0.0, 10_400.0, 10_400.0],
    }
    fams = [
        (
            home("SCOTLAND"),
            pair(
                [1, 0, 0], [1, 1, 1], c, {**works, "esa_income_appointee_saving": True}
            ),
        )
        for c in ("Y", "E")
    ]
    sim = build(fams, (2024, 2025, 2026), FROZEN, common)
    for y in (2025, 2026):
        lines.append(show("TWO comp Y,E", sim, y))
    # 3: the younger in 2023, the elder in 2024; then nobody in 2025
    for region in ("NORTH_EAST", "SCOTLAND"):
        fams = [(home(region), pair([1, 0, 0], [0, 1, 0], c)) for c in ("Y", "E")]
        sim = build(fams, YS, FROZEN, common)
        for y in YS:
            lines.append(show(f"THREE {region} comp Y,E", sim, y))
        sim = build(
            [(home(region), pair([1, 0, 0], [0, 1, 0], None))], YS, FROZEN, common
        )
        for y in YS[:2]:
            lines.append(show(f"THREE {region} assumed", sim, y))
    # 4: a saved award whose report stops
    fams = [
        (
            home("SCOTLAND"),
            pair([1, 0], [0, 0], "Y", {"esa_income_appointee_saving": True}),
        ),
        (
            home("SCOTLAND"),
            pair([1, 1], [0, 0], "Y", {"esa_income_appointee_saving": True}),
        ),
    ]
    sim = build(fams, (2025, 2026), FROZEN, common)
    lines.append(show("FOUR saved: report stops, goes on", sim, 2026))
    # worked household: both have reports, the partner's award has ended
    m = pair([1], [1], "Y")
    m[0]["esa_income_report_closed"] = True
    m[1]["esa_income_report_closed"] = False
    m[0]["esa_income_reported"] = 1_200.0
    c2 = {**common, "claimant_or_partner_esa_income": 4_000.0, "universal_credit": 0.0}
    lines.append(
        show("WORKED", build([(home("SCOTLAND"), m)], (2023,), None, c2), 2023)
    )
    say(lines)
