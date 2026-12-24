"""Throwaway: main's formulas and the repaired ones, in turn, on one machine."""

import time

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.model_api import WEEKS_IN_YEAR, select, where
from policyengine_uk.utils.pip import pip_category
from policyengine_uk.utils.supplied_inputs import supplied_by
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory

LONG = {"dl": "daily_living", "m": "mobility"}
CALLS = []


def category(c):
    def formula(person, period, parameters):
        CALLS.append(c)
        thresholds = parameters(period).gov.dwp.pip[LONG[c]].points_thresholds
        return pip_category(person, period, thresholds, c)

    return formula


def pip(c):
    def formula(person, period, parameters):
        CALLS.append(c)
        p = parameters(period).gov.dwp.pip[LONG[c]]
        category = person(f"pip_{c}_category", period)
        annual = (
            select(
                [
                    category == PIPCategory.ENHANCED,
                    category == PIPCategory.STANDARD,
                    category == PIPCategory.NONE,
                ],
                [p.enhanced, p.standard, 0],
            )
            * WEEKS_IN_YEAR
        )
        return where(person("uses_adp", period), 0, annual)

    return formula


def adp(c):
    def formula(person, period, parameters):
        CALLS.append(c)
        p = parameters(period).gov.social_security_scotland.adult_disability_payment[
            LONG[c]
        ]
        name = f"adp_{LONG[c]}_category"
        if supplied_by(person, name, period):
            category = person(name, period)
            enhanced = category == PIPCategory.ENHANCED
            standard = category == PIPCategory.STANDARD
        else:
            category = pip_category(
                person, period, p.points_thresholds, c, include_current_category=True
            )
            enhanced = category == PIPCategory.ENHANCED.index
            standard = category == PIPCategory.STANDARD.index
        weekly = select([enhanced, standard], [p.enhanced, p.standard])
        return where(person("uses_adp", period), weekly * WEEKS_IN_YEAR, 0)

    return formula


def base(kind, n, old):
    rng = np.random.default_rng(9)
    ids = np.arange(n)
    person = pd.DataFrame(
        {
            "person_id": ids,
            "person_benunit_id": ids,
            "person_household_id": ids,
            "age": rng.integers(17, 80, n),
        }
    )
    for c in ("dl", "m"):
        if kind == "category":
            person[f"pip_{c}_category"] = rng.choice(
                ["NONE", "STANDARD", "ENHANCED"], n
            )
        else:
            person[f"pip_{c}_points"] = rng.choice([-1, 0, 7, 8, 12, 30], n)
    sim = Simulation(
        dataset=UKSingleYearDataset(
            person=person,
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": 1.0,
                    "region": np.array(
                        ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
                    )[ids % 4],
                    "tenure_type": "OWNED_OUTRIGHT",
                    "rent": 0.0,
                    "council_tax": 0.0,
                }
            ),
            fiscal_year=2025,
        )
    )
    if old:
        for c in ("dl", "m"):
            for name, make in (
                (f"pip_{c}_category", category),
                (f"pip_{c}", pip),
                (f"adp_{LONG[c]}", adp),
            ):
                variable = sim.tax_benefit_system.variables[name]
                for start in list(variable.formulas):
                    variable.formulas[start] = make(c)
    return sim


@pytest.mark.parametrize("n", [100_000, 400_000])
@pytest.mark.parametrize("kind", ["category", "points"])
def test_timing(kind, n):
    sims = {"new": base(kind, n, False), "main": base(kind, n, True)}
    times = {"new": [], "main": []}
    totals = {}
    for turn in range(24):
        for which in ("new", "main") if turn % 2 else ("main", "new"):
            clone = sims[which].clone()
            for y in range(2025, 2030):
                clone.calculate("uses_adp", y)
            CALLS.clear()
            t = time.perf_counter()
            for y in range(2025, 2030):
                for v in ("pip_dl", "pip_m", "adp_daily_living", "adp_mobility"):
                    clone.calculate(v, y)
            times[which].append(1000 * (time.perf_counter() - t))
            assert bool(CALLS) == (which == "main")
            totals[which] = float(clone.calculate("pip_dl", 2027).sum())
    assert totals["new"] == totals["main"]
    raise AssertionError(
        f"TIMING {kind} {n} new {np.median(times['new']):.2f} main "
        f"{np.median(times['main']):.2f} min {min(times['new']):.2f} "
        f"{min(times['main']):.2f}"
    )
