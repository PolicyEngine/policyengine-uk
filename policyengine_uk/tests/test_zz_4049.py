import pytest
from policyengine_uk import Simulation


def one(name, age, reported, split=None, weeks=None):
    p = {"age": age, "state_pension_reported": reported}
    if split:
        year, share, addon, kind = split
        p["state_pension_flat_share"] = {year: share}
        p["state_pension_addon_weekly_base"] = {year: addon}
        p["state_pension_split_type"] = {year: kind}
    if weeks:
        p["state_pension_weeks_deferred"] = weeks
    return {name: p}


def sim(*homes):
    people, units, houses = {}, {}, {}
    for i, h in enumerate(homes):
        people.update(h)
        units[f"u{i}"] = {"members": list(h)}
        houses[f"h{i}"] = {"members": list(h)}
    return Simulation(situation={"people": people, "benunits": units, "households": houses})


CASES = {
    "1A": (2025, [one("a", {2025: 78}, {2024: 2600}, (2024, 0, 50, "BASIC"))]),
    "1B": (2016, [one("a", {2016: 78}, {2015: 5200}, (2015, 0, 100, "BASIC"))]),
    "2": (2026, [one("a", {2025: 70}, {2025: 7286.50}, (2025, 0.5, 25, "NEW")), one("b", {2025: 70}, {2025: 7286.50, 2026: 7286.50}, (2025, 0.5, 25, "NEW"))]),
    "2alone": (2026, [one("a", {2025: 70}, {2025: 7286.50}, (2025, 0.5, 25, "NEW"))]),
    "3": (2016, [one("a", {2015: 75}, {2015: 6029.40}, None, {2015: 400})]),
    "4A": (2026, [one("a", {2024: 80}, {2025: 9188.40})]),
    "4B": (2026, [one("a", {2024: 80}, {2025: 273})]),
}


@pytest.mark.parametrize("key", list(CASES))
def test_case(key):
    year, homes = CASES[key]
    try:
        got = sim(*homes).calculate("state_pension", year)
    except Exception as error:
        got = f"STOP {type(error).__name__}: {str(error)[:200]}"
    pytest.fail(f"RESULT {key} {got}")
