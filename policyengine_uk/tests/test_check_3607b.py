"""Throwaway check: one made-up person in each simulation, and exports."""

import warnings

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.tests.test_check_3607 import AWARD, DLA, NATIONS, PAY, WK, build, law, table_people

ROWS = [
    ({2025: 26, 2026: 26}, 2027),
    ({2025: 10, 2026: 42}, 2027),
    ({2023: 12, 2024: 40}, 2025),
    ({2025: 26}, 2026),
    ({2025: 52}, 2026),
]


def one(weeks, dla=13975, award=8230, ni=True):
    first = min(weeks, default=2025)
    return Simulation(situation={
        "people": {"p": {"age": {first: 40}, DLA: {first: dla / 100}, AWARD: {first: award / 100}, WK: weeks}},
        "benunits": {"b": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "region": {first: NATIONS[0] if ni else "WALES"}}}})


@pytest.mark.parametrize("row", range(5))
def test_rows(row):
    weeks, year = ROWS[row]
    got = [round(float(one(weeks).calculate(PAY, y)[0]), 2) for y in range(year, 2028)]
    assert not any(got), f"ROW {weeks} from {year}: {got}"


@pytest.mark.parametrize("seed", range(4))
def test_single(seed):
    rng = np.random.default_rng(300 + seed)
    bad, paid = [], 0
    for weeks, dla, award, ni in table_people(rng, 60):
        if not weeks:
            continue
        sim = one(weeks, dla, award, ni)
        years = list(range(min(weeks), 2030))
        due = law({**{y: 0 for y in years}, **weeks}, dla, award, ni)
        rng.shuffle(years)
        for y in years:
            got = float(sim.calculate(PAY, y)[0])
            paid += due[y] > 0
            if abs(got * 100 - due[y]) > 0.05:
                bad.append((weeks, y, got, due[y] / 100))
    assert not bad, f"SINGLE {len(bad)} {bad[:3]}"
    assert paid > 15


def left(sim, year):
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        UKSingleYearDataset.from_simulation(sim, year)
    return [str(w.message)[:200] for w in seen if WK in str(w.message)]


def test_warning_only_for_weeks_set_after_the_build():
    people = [({2025: 26, 2026: 30}, 13975, 8230, True)]
    built = build(people, "frame")
    later = build([({}, 13975, 8230, True)], "frame")
    later.set_input(WK, 2025, [26])
    later.set_input(WK, 2026, [30])
    sit = build(people, "situation")
    got = (len(left(built, 2026)), len(left(later, 2026)))
    assert got == (0, 1), f"WARN {got}"


def test_a_situation_warns():
    people = [({2025: 26, 2026: 30}, 13975, 8230, True)]
    try:
        n = len(left(build(people, "situation"), 2026))
    except Exception as error:
        n = repr(error)[:150]
    assert n == "x", f"SITUATION {n}"
