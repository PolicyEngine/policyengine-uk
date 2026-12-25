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


def val(sim, name, year):
    return np.asarray(sim.calculate(name, year)).astype(float).round(2).tolist()


HB = "is_housing_benefit_benefit_cap_exempt_specified_benefit"
UC = "is_uc_benefit_cap_exempt_specified_benefit"
ON = "is_on_income_related_esa"
NO_UC = {"would_claim_uc": False}


def test_household_1_moves():
    for region, paid, y, e in (
        ("NORTH_EAST", "cold_weather_payment", 0, 25),
        ("SCOTLAND", W, 0, 58.75),
    ):
        home = {"region": region, "cold_weather_payment_periods": 1.0}
        fams = [(home, pair([1, 0, 0], [0, 1, 0], c)) for c in ("Y", "E")]
        sim = build(fams, YS, FROZEN, NO_UC)
        assert val(sim, "esa_income", 2024) == [4000, 4000]
        assert val(sim, ON, 2024) == [0, 1, 0, 1]
        assert val(sim, HB, 2024) == [0, 1]
        assert val(sim, UC, 2024) == [0, 1]
        assert val(sim, paid, 2024) == [y, e]
        assert val(sim, ON, 2023) == [1, 0, 1, 0]
    sim = build(
        [({"region": "SCOTLAND"}, pair([1, 0, 0], [0, 1, 0], None))], YS, FROZEN, NO_UC
    )
    assert val(sim, "has_own_esa_award", 2024) == [0, 1]
    assert val(sim, "esa_includes_support_component", 2024) == [0, 1]


def test_household_1_saving():
    more = {"esa_income_appointee_saving": True}
    fams = [
        ({"region": "SCOTLAND"}, pair([1, 0], [0, 0], "Y", more)),
        ({"region": "SCOTLAND"}, pair([1, 1], [0, 0], "Y", more)),
    ]
    sim = build(fams, (2025, 2026), FROZEN, NO_UC)
    assert val(sim, W, 2026) == [0, 62]
    share = val(sim, "esa_income_payable_share", 2026)
    assert share == [round(86 / 365, 2)] * 2 + [1, 1]


def test_household_2_ends():
    fams = [({"region": "SCOTLAND"}, pair([1, 0], [0, 0], "Y"))]
    sim = build(fams, (2015, 2016), FROZEN, NO_UC)
    assert val(sim, "esa_income", 2024) == [4000]
    assert val(sim, "esa_income", 2025) == [0]
    assert val(sim, W, 2025) == [0]


def test_household_3_one_can_claim():
    work = {
        "weekly_hours": [0.0, 20.0, 20.0],
        "employment_income": [0.0, 10_400.0, 10_400.0],
    }
    save = {"esa_income_appointee_saving": True}
    fams = [
        ({"region": "SCOTLAND"}, pair([1, 0, 0], [1, 1, 1], "Y", work)),
        ({"region": "SCOTLAND"}, pair([1, 0, 0], [1, 1, 1], "E", {**work, **save})),
    ]
    sim = build(fams, (2024, 2025, 2026), FROZEN, NO_UC)
    assert val(sim, ON, 2025) == [0, 1, 0, 1]
    assert val(sim, HB, 2025) == [0, 1]
    assert val(sim, UC, 2025) == [0, 1]
    assert val(sim, W, 2026) == [0, 0]


def test_worse_couples_named_in_the_description():
    """Component on the dataset year's reporter; later reports name the other,
    or nobody and the other is the head."""
    scotland = {"region": "SCOTLAND"}
    young_head = pair(
        [0, 0, 0], [1, 0, 0], "E", {"is_benunit_head": True}, {"is_benunit_head": False}
    )
    fams = [
        (scotland, pair([1, 0, 0], [0, 1, 1], "Y")),
        (scotland, young_head),
        (scotland, pair([1, 1, 1], [0, 0, 0], "Y")),
    ]
    sim = build(fams, YS, FROZEN, NO_UC)
    assert val(sim, W, 2023) == [55.05, 55.05, 55.05]
    assert val(sim, W, 2024) == [0, 0, 58.75]
