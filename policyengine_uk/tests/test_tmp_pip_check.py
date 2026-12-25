import time

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import (
    UKMultiYearDataset,
    UKSingleYearDataset,
)
from policyengine_uk.utils.pip import activity_evidence

S = {
    "pip_dl_preparing_food": [0, 2, 2, 2, 4, 8],
    "pip_dl_taking_nutrition": [0, 2, 2, 4, 6, 10],
    "pip_dl_managing_therapy": [0, 1, 2, 4, 6, 8],
    "pip_dl_washing_and_bathing": [0, 2, 2, 2, 3, 4, 8],
    "pip_dl_managing_toilet_needs": [0, 2, 2, 4, 6, 8],
    "pip_dl_dressing_and_undressing": [0, 2, 2, 2, 4, 8],
    "pip_dl_communicating_verbally": [0, 2, 4, 8, 12],
    "pip_dl_reading_and_understanding": [0, 2, 2, 4, 8],
    "pip_dl_engaging_with_people": [0, 2, 4, 8],
    "pip_dl_making_budgeting_decisions": [0, 2, 4, 6],
    "pip_m_planning_and_following_journeys": [0, 4, 8, 10, 10, 12],
    "pip_m_moving_around": [0, 4, 8, 10, 12, 12],
}
ADPC = {"dl": "adp_daily_living_category", "m": "adp_mobility_category"}
PAY = {"dl": ("pip_dl", "adp_daily_living"), "m": ("pip_m", "adp_mobility")}


def sim(people, regions, size=1, **kw):
    names = list(people)
    groups = [names[i : i + size] for i in range(0, len(names), size)]
    return Simulation(
        situation={
            "people": {n: {"age": {"2023": 40}, **v} for n, v in people.items()},
            "benunits": {f"b{i}": {"members": g} for i, g in enumerate(groups)},
            "households": {
                f"h{i}": {
                    "members": g,
                    "region": {"2023": regions[i % len(regions)]},
                }
                for i, g in enumerate(groups)
            },
        },
        **kw,
    )


def amounts(s, comp, year):
    return sum(np.asarray(s.calculate(v, year), dtype=float) for v in PAY[comp])


def band(p):
    return 2 if p >= 12 else 1 if p >= 8 else 0


def reference(inputs, adp, comp, year):
    """My own: walk the years upwards, keep a state."""
    letters, award, seen = {}, None, False
    for y in range(2023, year + 1):
        k = str(y)
        new = False
        for v in S:
            if v.startswith(f"pip_{comp}_"):
                x = inputs.get(v, {}).get(k, "NOT_GIVEN")
                if x != "NOT_GIVEN":
                    letters[v] = S[v]["ABCDEFG".index(x)]
                    new = seen = True
        if new:
            award = band(sum(letters.values()))
        x = inputs.get(f"pip_{comp}_activity_points", {}).get(k, -1)
        if x != -1:
            award, seen = band(x), True
        x = inputs.get(f"pip_{comp}_points", {}).get(k, -1)
        if x != -1:
            award = band(x)
        for v in (f"pip_{comp}_category", *([ADPC[comp]] if adp else [])):
            x = inputs.get(v, {}).get(k, "NONE")
            if x != "NONE":
                award = {"STANDARD": 1, "ENHANCED": 2}[x]
    return award if seen else None


def test_reviewer_p1_p2():
    out = []
    for region in ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        a = {
            "pip_dl_communicating_verbally": {"2026": "E"},
            "pip_m_moving_around": {"2026": "E"},
        }
        b = {
            "pip_dl_activity_points": {"2026": 8},
            "pip_m_activity_points": {"2026": 8},
        }
        s = sim({"a": a, "b": b}, [region])
        out.append(
            (
                region,
                {
                    v: np.asarray(s.calculate(v, 2026), dtype=float).round(2).tolist()
                    for v in (*PAY["dl"], *PAY["m"], "receives_enhanced_pip_dl")
                },
            )
        )
    s = sim(
        {
            "a": {
                "pip_dl_communicating_verbally": {"2024": "E"},
                "pip_dl_points": {"2025": 0},
                "pip_dl_activity_points": {"2026": 8},
            },
            "b": {
                "pip_dl_points": {"2025": 0},
                "pip_dl_activity_points": {"2026": 8},
            },
        },
        ["LONDON"],
    )
    out.append(("P2", s.calculate("pip_dl", 2026).tolist()))
    for given in ({"2026": "NOT_GIVEN"}, {"2027": "F"}):
        s = sim({"a": {"pip_dl_preparing_food": given}}, ["LONDON"])
        out.append(
            (
                "P3",
                given,
                s.calculate("pip_dl", 2026).tolist(),
                s.get_holder("pip_dl_activity_points").get_known_periods(),
            )
        )
    print("\n".join(f"LOOK {o}" for o in out))
    raise AssertionError("\n".join(map(str, out)))


@pytest.mark.parametrize("seed,rate", [(1, 0.04), (2, 0.1), (3, 0.25)])
def test_drawn(seed, rate):
    rng = np.random.default_rng(seed)
    pool = {v: ["NOT_GIVEN", *"ABCDEFG"[: len(p)]] for v, p in S.items()}
    for c in ("dl", "m"):
        pool[f"pip_{c}_activity_points"] = [-1, 0, 7, 7.99, 8, 11, 11.99, 12, -5, 72]
        pool[f"pip_{c}_points"] = [-1, 0, 7, 8, 11, 12, -5]
        pool[f"pip_{c}_category"] = ["NONE", "STANDARD", "ENHANCED"]
        pool[ADPC[c]] = ["NONE", "STANDARD", "ENHANCED"]
    people = {}
    for i in range(240):
        p = people[f"p{i}"] = {"age": {"2023": int(rng.choice([10, 15, 40, 80]))}}
        for v, vals in pool.items():
            for y in range(2023, 2028):
                if rng.random() < rate:
                    p.setdefault(v, {})[str(y)] = vals[rng.integers(len(vals))]
    regions = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
    s = sim(people, regions, size=3)
    plain = sim(
        {
            n: {k: x for k, x in v.items() if k not in S and "activity" not in k}
            for n, v in people.items()
        },
        regions,
        size=3,
    )
    checked = 0
    bad = []
    # Later years first, so that a cached later value can't leak into an earlier.
    years = [2028, 2023, 2026, 2025, 2027, 2024]
    for year in years:
        adp = np.asarray(s.calculate("uses_adp", year))
        gov = s.tax_benefit_system.parameters(year).gov
        for c, name in (("dl", "daily_living"), ("m", "mobility")):
            r = gov.dwp.pip[name]
            q = gov.social_security_scotland.adult_disability_payment[name]
            got, base = amounts(s, c, year), amounts(plain, c, year)
            for i, (n, v) in enumerate(people.items()):
                e = reference(v, adp[i], c, year)
                node = q if adp[i] else r
                want = (
                    base[i]
                    if e is None
                    else 52 * [0, node.standard, node.enhanced][e]
                )
                checked += e is not None
                if abs(got[i] - want) > 0.05:
                    bad.append((year, c, n, bool(adp[i]), got[i], want, v))
    assert not bad, (len(bad), checked, bad[:3])
    assert checked > 300


def test_set_after_calculation_and_branches():
    s = sim({"a": {}, "b": {"pip_dl_points": {"2025": 12}}}, ["LONDON"])
    assert s.calculate("pip_dl", 2026).astype(float).round(1).tolist() == [0, 5959.2]
    br = s.get_branch("mine")
    br.set_input("pip_dl_communicating_verbally", 2026, np.array(["E", "NOT_GIVEN"]))
    assert br.calculate("pip_dl", 2026).astype(float).round(1).tolist() == [5959.2, 5959.2]
    assert s.calculate("pip_dl", 2026).astype(float).round(1).tolist() == [0, 5959.2]
    c = s.clone()
    c.set_input("pip_dl_activity_points", 2026, np.array([-1, 8]))
    assert c.calculate("pip_dl", 2026).astype(float).round(1).tolist() == [0, 3988.4]
    assert s.calculate("pip_dl", 2026).astype(float).round(1).tolist() == [0, 5959.2]
    s.set_input("pip_dl_communicating_verbally", 2026, np.array(["D", "A"]))
    assert s.calculate("pip_dl", 2026).astype(float).round(1).tolist() == [3988.4, 0]
    s.set_input("pip_dl_activity_points", 2026, np.array([12, -1]))
    assert s.calculate("pip_dl", 2026).astype(float).round(1).tolist() == [5959.2, 0]
    s.set_input("pip_dl_category", 2026, np.array(["STANDARD", "NONE"]))
    assert s.calculate("pip_dl", 2026).astype(float).round(1).tolist() == [3988.4, 0]
    # B: nothing left but the 2025 total of 12 once the A is withdrawn.
    s.set_input("pip_dl_communicating_verbally", 2026, np.array(["D", "NOT_GIVEN"]))
    s.set_input("pip_dl_category", 2026, np.array(["STANDARD", "ENHANCED"]))
    assert s.calculate("pip_dl", 2026).astype(float).round(1).tolist() == [3988.4, 5959.2]


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
def test_reform_fractions_on_the_limit(region):
    node = (
        "gov.dwp.pip.daily_living"
        if region == "LONDON"
        else "gov.social_security_scotland.adult_disability_payment.daily_living"
    )
    span = "2026-01-01.2030-12-31"
    people = {
        "a": {
            "pip_dl_preparing_food": {"2026": "E"},
            "pip_dl_washing_and_bathing": {"2026": "E"},
        },
        "b": {"pip_dl_activity_points": {"2026": 7.7}},
        "c": {"pip_dl_category": {"2026": "ENHANCED"}},
    }
    s = sim(
        people,
        [region],
        reform={
            f"{node}.descriptor_points.preparing_food.E": {span: 3.3},
            f"{node}.descriptor_points.washing_and_bathing.E": {span: 4.4},
            f"{node}.points_thresholds.standard": {span: 7.7},
        },
    )
    assert amounts(s, "dl", 2026).astype(float).round(1).tolist() == [3988.4, 3988.4, 5959.2]
    # The other nation's points leave this one alone.
    other = "gov.dwp.pip.daily_living" if region == "SCOTLAND" else (
        "gov.social_security_scotland.adult_disability_payment.daily_living"
    )
    t = sim(
        people,
        [region],
        reform={f"{other}.descriptor_points.preparing_food.E": {span: 12}},
    )
    assert amounts(t, "dl", 2026).astype(float).round(1).tolist() == [0, 0, 5959.2]


def test_axes():
    s = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2026": 40},
                    "pip_dl_activity_points": {"2026": None},
                },
                "b": {
                    "age": {"2026": 40},
                    "pip_dl_communicating_verbally": {"2026": "E"},
                },
            },
            "benunits": {"x": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "region": {"2026": "LONDON"}}},
            "axes": [
                [
                    {
                        "name": "pip_dl_activity_points",
                        "min": 0,
                        "max": 14,
                        "count": 15,
                        "period": "2026",
                    }
                ]
            ],
        }
    )
    got = s.calculate("pip_dl", 2026).astype(float).round(1).reshape(15, 2)
    assert got[:, 0].tolist() == [0] * 8 + [3988.4] * 4 + [5959.2] * 3
    assert set(got[:, 1].tolist()) == {5959.2}


def year_data(year, **cols):
    n = len(next(iter(cols.values())))
    ids = np.arange(n)
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": 40,
                **cols,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": "LONDON",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=year,
    )


def test_many_years_of_data():
    d = UKMultiYearDataset(
        datasets=[
            year_data(
                2025,
                pip_dl_category=["NONE", "STANDARD", "ENHANCED", "NONE"],
                pip_dl_communicating_verbally=["E", "E", "NOT_GIVEN", "NOT_GIVEN"],
            ),
            year_data(
                2026,
                pip_dl_category=["NONE", "NONE", "NONE", "NONE"],
                pip_dl_communicating_verbally=["NOT_GIVEN", "D", "NOT_GIVEN", "E"],
            ),
        ]
    )
    s = Simulation(dataset=d)
    a = [s.calculate("pip_dl", y).astype(float).round(1).tolist() for y in (2025, 2026)]
    assert a == [[5740.8, 3842.8, 5740.8, 0], [5959.2, 3988.4, 0, 5959.2]]


def test_time():
    n = 100_000
    rng = np.random.default_rng(0)
    s = Simulation(
        dataset=year_data(2026, pip_dl_category=rng.choice(["NONE", "STANDARD"], n))
    )
    from policyengine_core.periods import period

    p = s.populations["person"]
    t = time.perf_counter()
    for _ in range(100):
        assert activity_evidence(p, period("2026"), "dl") is None
    spent = (time.perf_counter() - t) / 100
    assert spent < 0.002, spent


def test_on_disk():
    s = sim({"a": {}, "b": {}}, ["LONDON"])
    values = {
        "pip_dl_communicating_verbally": ["E", "NOT_GIVEN"],
        "pip_dl_activity_points": [-1, 8],
        "pip_dl_category": ["NONE", "ENHANCED"],
    }
    want = [[5959.2, 0], [5959.2, 3988.4], [5959.2, 5959.2]]
    for (v, x), w in zip(values.items(), want):
        h = s.get_holder(v)
        from policyengine_core.experimental.memory_config import MemoryConfig

        s.memory_config = MemoryConfig(max_memory_occupation=0.0)
        h._disk_storage = h.create_disk_storage()
        h._on_disk_storable = True
        s.set_input(v, 2026, np.array(x))
        assert h._memory_storage.get(s_period(), "default") is None
        assert h._disk_storage.get(s_period(), "default") is not None
        assert s.calculate("pip_dl", 2026).astype(float).round(1).tolist() == w


def s_period():
    from policyengine_core.periods import period

    return period("2026")
