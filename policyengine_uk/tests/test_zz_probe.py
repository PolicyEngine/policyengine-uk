import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario


def fam(year, mother, baby, unit, region="LONDON", extra=None, scenario=None):
    people = {"g": {"age": {year: 45}, "is_claimant_or_partner": {year: True}, "is_parent": {year: True}},
              "m": {k: {year: v} for k, v in mother.items()},
              "b": {k: {year: v} for k, v in baby.items()}}
    if extra:
        people["b2"] = {k: {year: v} for k, v in extra.items()}
    s = Simulation(situation={"people": people, "benunits": {"u": {"members": list(people), **{k: {year: v} for k, v in unit.items()}}},
        "households": {"h": {"members": list(people), "region": {year: region}}}}, scenario=scenario)
    return [round(float(x), 2) for x in s.calculate("healthy_start_vouchers", year)]


UC = {"universal_credit": 1000}
M = {"current_education": "LOWER_SECONDARY", "is_parent": True}
CASES = {
    "IS early birth, mother 16 on 6 July 2024": (386.75, 2024, M | {"age": 16, "date_of_birth": 20080706}, {"age": 0, "date_of_birth": 20240406, "healthy_start_estimated_delivery_date": 20240606}, {"income_support": 4000}),
    "IS early birth 6 Feb 2024 due 6 May, mother 16 on 6 Mar 2025": (221 + 4.25 * 52 / 12, 2024, M | {"age": 15, "date_of_birth": 20090306}, {"age": 0, "date_of_birth": 20240206, "healthy_start_estimated_delivery_date": 20240506}, {"income_support": 4000}),
    "same on UC": (221, 2024, M | {"age": 15, "date_of_birth": 20090306}, {"age": 0, "date_of_birth": 20240206, "healthy_start_estimated_delivery_date": 20240506}, UC),
    "16, no birth date": (483.60, 2026, M | {"age": 16}, {"age": 0}, UC),
    "15, no birth date": (241.80, 2026, M | {"age": 15}, {"age": 0}, UC),
    "17, no birth date": (483.60, 2026, M | {"age": 17}, {"age": 0}, UC),
    "15 not flagged": (483.60, 2026, M | {"age": 15, "is_parent": False}, {"age": 0}, UC),
    "baby born after the birthday": (4.65 * 2 * 26, 2026, M | {"age": 16, "date_of_birth": 20100706}, {"age": 0, "date_of_birth": 20261006}, UC),
    "report 1": (423.15, 2026, M | {"age": 16, "date_of_birth": 20100706}, {"age": 0, "date_of_birth": 20260406}, UC),
    "report 2": (302.25, 2026, M | {"age": 15, "date_of_birth": 20110106}, {"age": 0, "date_of_birth": 20260406}, UC),
}


@pytest.mark.parametrize("name", CASES)
def test_case(name):
    want, *a = CASES[name]
    got = fam(*a)
    assert got[2] == pytest.approx(want, abs=0.02), (name, got)
    assert got[:2] == [0, 0]


def test_twins_and_scotland():
    m = M | {"age": 16, "date_of_birth": 20100706}
    b = {"age": 0, "date_of_birth": 20260406}
    assert fam(2026, m, b, UC, extra=b)[2:] == [423.15, 423.15]
    assert fam(2026, m, b, UC, region="SCOTLAND") == [0, 0, 0]


def test_reform():
    m = M | {"age": 16, "date_of_birth": 20100706}
    b = {"age": 0, "date_of_birth": 20260406}
    r = Scenario(parameter_changes={"gov.dhsc.healthy_start.mother_age_limit": {"2026-01-01": 15}})
    assert fam(2026, m, b, UC, scenario=r)[2] == pytest.approx(483.60, abs=0.02)
    r = Scenario(parameter_changes={"gov.dhsc.healthy_start.mother_age_limit": {"2026-01-01": 17}})
    assert fam(2026, m, b, UC, scenario=r)[2] == pytest.approx(241.80, abs=0.02)
