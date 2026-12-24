"""Throwaway check: outputs for people with no activity descriptors."""

import hashlib
import json
import time

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset

REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
OUT = [
    "pip_dl_category",
    "pip_m_category",
    "adp_daily_living_category",
    "adp_mobility_category",
    "pip_dl",
    "pip_m",
    "pip",
    "adp_daily_living",
    "adp_mobility",
    "receives_enhanced_pip_dl",
    "has_enhanced_pip_dl_award",
]
MONEY = ["universal_credit", "household_benefits", "household_net_income"]


def draw(seed, density, n):
    rng = np.random.default_rng(seed)
    people = []
    for i in range(n):
        p = {"age": {"2022": int(rng.integers(17, 80))}}
        for c, adp in (("dl", "adp_daily_living"), ("m", "adp_mobility")):
            for v, choices in {
                f"pip_{c}_category": ["NONE", "STANDARD", "ENHANCED"],
                f"{adp}_category": ["NONE", "STANDARD", "ENHANCED"],
                f"pip_{c}_points": [-1, 0, 7, 8, 11, 12, 40],
            }.items():
                for y in range(2022, 2028):
                    if (seed + y + len(v)) % 3 and rng.random() < density:
                        p.setdefault(v, {})[str(y)] = choices[
                            int(rng.integers(len(choices)))
                        ]
        if rng.random() < 0.4:
            p["has_transferred_to_adp"] = {"2024": True}
        people.append(p)
    return people


def simulation(people, **kw):
    names = [f"p{i}" for i in range(len(people))]
    return Simulation(
        situation={
            "people": dict(zip(names, people)),
            "benunits": {f"b{n}": {"members": [n]} for n in names},
            "households": {
                f"h{n}": {"members": [n], "region": {"2022": REGIONS[i % 4]}}
                for i, n in enumerate(names)
            },
        },
        **kw,
    )


def digest(sim, years, names):
    h = hashlib.sha256()
    total = 0.0
    for y in years:
        for v in names:
            a = np.asarray(sim.calculate(v, y))
            if a.dtype.kind in "OUS":
                h.update(json.dumps([str(x) for x in a]).encode())
            else:
                a = a.astype(float)
                total += float(a.sum())
                h.update(a.tobytes())
    return f"{h.hexdigest()[:20]} total {total:.2f}"


REFORM = {
    "gov.dwp.pip.daily_living.points_thresholds.standard": {
        "2015-01-01.2035-12-31": 11
    },
    "gov.dwp.pip.mobility.enhanced": {"2015-01-01.2035-12-31": 100},
}


@pytest.mark.parametrize("seed,density", [(1, 0.03), (2, 0.3), (3, 0.0005)])
@pytest.mark.parametrize("reformed", [False, True])
def test_situation(seed, density, reformed):
    kw = {"reform": REFORM} if reformed else {}
    sim = simulation(draw(seed, density, 400), **kw)
    d = digest(sim, range(2023, 2030), OUT)
    m = digest(sim, (2025, 2026), MONEY)
    raise AssertionError(f"DIGEST situation {seed} {reformed} {d} money {m}")


def dataset(kind, n):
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
    return UKSingleYearDataset(
        person=person,
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": np.array(REGIONS)[ids % 4],
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=2025,
    )


@pytest.mark.parametrize("kind", ["category", "points"])
def test_dataset(kind):
    sim = Simulation(dataset=dataset(kind, 5000))
    d = digest(sim, range(2025, 2031), OUT)
    m = digest(sim, (2025, 2026), MONEY)
    base = Simulation(dataset=dataset(kind, 100_000))
    base.calculate("uses_adp", 2025)
    times = []
    for _ in range(15):
        clone = base.clone()
        for y in range(2025, 2030):
            clone.calculate("uses_adp", y)
        t = time.perf_counter()
        for y in range(2025, 2030):
            for v in ("pip_dl", "pip_m", "adp_daily_living", "adp_mobility"):
                clone.calculate(v, y)
        times.append(time.perf_counter() - t)
    a = np.random.default_rng(0).random(2_000_000)
    ref = []
    for _ in range(15):
        t = time.perf_counter()
        np.where(a > 0.5, a, -a).sum()
        ref.append(time.perf_counter() - t)
    raise AssertionError(
        f"DIGEST dataset {kind} {d} money {m} median ms "
        f"{1000 * np.median(times):.2f} reference {1000 * np.median(ref):.2f}"
    )
