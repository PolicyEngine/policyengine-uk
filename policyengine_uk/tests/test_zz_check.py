"""Throwaway: more hand-worked households for Healthy Start."""

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

LA = {"is_looked_after_by_local_authority": True}
IN = {"healthy_start_mother_location": "IN_BENEFIT_UNIT"}
OUT = {"healthy_start_mother_location": "ELSEWHERE"}
UC = {"universal_credit": 1_000}
A = {"age": 30}
MULT = "gov.dhsc.healthy_start.higher_rate_multiplier"


def run(families, year=2026, **kw):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (region, unit, people) in enumerate(families):
        names = [f"p{i}_{j}" for j in range(len(people))]
        for n, p in zip(names, people):
            s["people"][n] = {k: {year: v} for k, v in p.items()}
        s["benunits"][f"b{i}"] = {
            "members": names,
            **{k: {year: v} for k, v in unit.items()},
        }
        s["households"][f"h{i}"] = {"members": names, "region": {year: region}}
    sim = Simulation(situation=s, **kw)
    return [round(float(x), 2) for x in np.asarray(sim.calculate("healthy_start_vouchers", year))]


def born(d, age=0):
    return {"age": age, "date_of_birth": d}


IS = {"universal_credit": 0, "income_support": 4_000}
B = born(20260406)
CASES = {
    "2020 before the scheme's cover": (2020, ("LONDON", UC, [A, born(20200406) | LA | IN]), [0, 0]),
    "2021": (2021, ("LONDON", UC, [A, born(20210406) | LA | IN]), [0, 221]),
    "2023 both": (2023, ("WALES", UC, [A, born(20230406)]), [0, 442]),
    "2030": (2030, ("LONDON", UC, [A, born(20300406) | LA | IN]), [0, 241.80]),
    "input on the mother does nothing": (2026, ("LONDON", UC, [A | IN, B | LA]), [0, 0]),
    "elsewhere on a looked-after baby": (2026, ("LONDON", UC, [A, B | LA | OUT]), [0, 0]),
    "a couple": (2026, ("LONDON", UC, [A, {"age": 32}, B | LA | IN]), [0, 0, 241.80]),
    "northern ireland on income support": (
        2024, ("NORTHERN_IRELAND", IS, [A, born(20240406) | LA | IN]), [0, 221]),
    "due date before birth": (
        2024, ("LONDON", IS, [A, born(20230706, 1) | LA | IN
                | {"healthy_start_estimated_delivery_date": 20230606}]), [0, 55.25]),
    "twins, mother turns 16 in october": (
        2026,
        ("LONDON", UC, [
            {"age": 45, "is_parent": True, "is_claimant_or_partner": True},
            {"age": 16, "date_of_birth": 20101006, "is_parent": True,
             "current_education": "LOWER_SECONDARY"},
            B, B | LA | IN]),
        [0, 0, 362.70, 120.90]),
    "supplied zero wins": (
        2026, ("LONDON", UC, [A | {"healthy_start_vouchers": 0}, B | {"healthy_start_vouchers": 0}]), [0, 0]),
    "supplied 100 wins": (
        2026, ("LONDON", UC, [A | {"healthy_start_vouchers": 0}, B | LA | IN | {"healthy_start_vouchers": 100}]),
        [0, 100]),
}


@pytest.mark.parametrize("name", CASES)
def test_households(name):
    year, family, expected = CASES[name]
    assert run([family], year) == pytest.approx(expected, abs=0.02)


@pytest.mark.parametrize("multiplier, only_hers, both", [
    (0, 0, 0), (0.5, 0, 120.90), (1, 0, 241.80), (2, 241.80, 483.60), (2.5, 362.70, 604.50)])
def test_multiplier(multiplier, only_hers, both):
    got = run([("LONDON", UC, [A, B | LA | IN]), ("LONDON", UC, [A, B])],
              scenario=Scenario(parameter_changes={MULT: {"2026": multiplier}}))
    assert got == pytest.approx([0, only_hers, 0, both], abs=0.02)


@pytest.mark.parametrize("path, value, expected", [
    ("gov.dhsc.healthy_start.basic_rate", 0, [0, 0, 0, 0]),
    ("gov.dhsc.healthy_start.higher_rate_age_limit", 0, [0, 0, 0, 241.80]),
    ("gov.dhsc.healthy_start.child_age_limit", 0, [0, 0, 0, 0]),
    ("gov.dhsc.healthy_start.income_limit.universal_credit", -1, [0, 0, 0, 0]),
])
def test_other_levers(path, value, expected):
    got = run([("LONDON", UC, [A, B | LA | IN]), ("LONDON", UC, [A, B])],
              scenario=Scenario(parameter_changes={path: {"2026": value}}))
    assert got == pytest.approx(expected, abs=0.02)
