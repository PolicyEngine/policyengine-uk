"""Throwaway: reviewer's households, run on the repaired files and on main."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario

T = "gov.dwp.state_pension.triple_lock"
LONG = "year:2030-01-01:100"
FREEZE = {f"{T}.active": {LONG: False}, f"{T}.outturn": {"2030": 0}}
probe = Simulation(situation={"people": {"p": {"age": {2026: 70}}}})
ADJUSTED = probe.tax_benefit_system.parameters.get_child(
    f"{T}.earnings_path_guarantee"
)("2030-04-30")


def household(year, reported, region="LONDON", changes=None, by_dict=False):
    people = {
        "new": {"age": {year: 70}, "state_pension_reported": {year: reported}},
        "basic": {
            "age": {year: 84},
            "state_pension_type": {str(y): "BASIC" for y in range(year, 2041)},
            "state_pension_reported": {year: 0},
        },
        "none": {"age": {year: 40}},
    }
    names = list(people)
    situation = {
        "people": people,
        "benunits": {
            "a": {"members": ["new"]},
            "b": {"members": ["basic"]},
            "c": {"members": ["none"]},
        },
        "households": {"h": {"members": names, "region": {year: region}}},
    }
    if by_dict:
        return Simulation(situation=situation, reform=changes)
    return Simulation(
        situation=situation,
        scenario=changes
        and Scenario(parameter_changes=changes, applied_before_data_load=True),
    )


def test_report_2035():
    s = household(2035, 13_000)
    got = [float(s.calculate("state_pension", y)[0]) for y in (2035, 2036, 2037)]
    want = [13_000, 13_468.96, 13_981.48] if ADJUSTED else [13_000, 13_467.98, 13_979.45]
    assert got == pytest.approx(want, abs=0.006)
    assert float(s.calculate("state_pension", 2036)[1]) == 0
    assert float(s.calculate("state_pension", 2036)[2]) == 0


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("by_dict", [True, False])
def test_report_freeze_paid(region, by_dict):
    s = household(2026, 241.30 * 52, region, FREEZE, by_dict)
    weekly = [float(s.calculate("state_pension", y)[0]) / 52 for y in range(2029, 2033)]
    assert weekly == pytest.approx([265.70, 265.70, 272.35, 279.45], abs=1e-3)
    b = getattr(s, "baseline", None) or household(2026, 241.30 * 52, region)
    weekly = [float(b.calculate("state_pension", y)[0]) / 52 for y in range(2029, 2035)]
    want = [265.70, 272.35, 279.15, 286.15, 294.15, 303.25]
    if not ADJUSTED:
        want = [265.70, 272.35, 279.15, 286.40, 294.70, 303.85]
    assert weekly == pytest.approx(want, abs=1e-3)


@pytest.mark.parametrize("by_dict", [True, False])
def test_off_for_one_year(by_dict):
    s = household(2026, 1_000, "WALES", {f"{T}.active": {"2031": False}}, by_dict)
    g = s.tax_benefit_system.parameters.gov.economic_assumptions.yoy_growth.triple_lock
    assert [g(f"{y}-01-01") for y in range(2030, 2035)] == pytest.approx(
        [0.025, 0.025, 0.026, 0.029, 0.031]
    )


def test_category_d_and_basic():
    p = probe.tax_benefit_system.parameters.gov.dwp.state_pension
    want = (131.25, 219.25) if ADJUSTED else (131.40, 219.45)
    assert (
        p.category_d.amount("2032-06-01"),
        p.basic_state_pension.amount("2032-06-01"),
    ) == pytest.approx(want)
