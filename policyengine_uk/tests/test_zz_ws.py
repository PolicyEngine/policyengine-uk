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


def space(sim):
    """The globals that this simulation's own copy of the formula reads."""
    variable = sim.tax_benefit_system.get_variable(W)
    f = list(variable.formulas.values())[0].__globals__
    return f if "holds_couple_esa_award" in f else None


def use_unchanged_rule(sim, monkeypatch):
    if space(sim) is not None:
        monkeypatch.setitem(space(sim), "holds_couple_esa_award", unchanged)
    return sim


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


def digest(name, v):
    raw = (v.astype(str) if v.dtype.kind in "OU" else v).tobytes()
    return hashlib.sha1(name.encode() + raw).hexdigest()[:4]


@pytest.mark.parametrize("year", [2024, 2025, 2026])
@pytest.mark.parametrize("reform", [None, FROZEN])
def test_payment_given(year, reform):
    """The payment given as nil on both sides of a comparison with current law."""
    years = (2024, 2025, 2026)
    families, common = drawn(300, years, 3267)
    nil = np.zeros(len(families))
    lines = [f"GIVEN {year} reform={reform is not None}"]
    one = build(families, years, reform, common)
    one.set_input(W, year, nil)
    values, _ = every_variable(one, year)
    names = sorted(values)
    block = names[1260:1320]
    lines.append("one side: " + " ".join(f"{n}={digest(n, values[n])}" for n in block))
    both = build(families, years, reform, common)
    has = getattr(both, "baseline", None) is not None
    if has:
        both.baseline.set_input(W, year, nil)
    both.set_input(W, year, nil)
    if not has and getattr(both, "baseline", None) is not None:
        both.baseline.set_input(W, year, nil)
    values, _ = every_variable(both, year)
    out = []
    for i in range(0, len(names), 60):
        h = "".join(digest(n, values[n]) for n in names[i : i + 60])
        out.append(hashlib.sha1(h.encode()).hexdigest()[:4])
    r = "relative_income_change"
    lines.append(f"both sides (baseline there first {has}): {' '.join(out)}")
    lines.append(f"{r} both sides={digest(r, values[r])}")
    say(lines)
