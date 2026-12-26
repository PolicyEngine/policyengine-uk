"""Annual UC awards when a temporary exemption ends."""

import pytest

from policyengine_uk import Simulation


def trader(year, profit, startup):
    return {
        "age": {year: 35},
        "self_employment_income": {year: profit, year + 1: profit},
        "hours_worked": {year: 1_900},
        "employment_status": {year: "FT_SELF_EMPLOYED"},
        "uc_is_in_startup_period": startup,
    }


def singles(year, people, regions):
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                name: {"members": [name], "would_claim_uc": {year: True}}
                for name in people
            },
            "households": {
                name: {"members": [name], "region": {year: region}}
                for name, region in zip(people, regions, strict=True)
            },
        }
    )


def test_suspension_is_independent_of_startup_and_protected_months():
    people = {
        "expired": trader(2019, 4_000, {2019: True}),
        "ordinary": trader(2019, 4_000, {}),
        "protected": trader(2019, 4_000, {2019: True, 2021: True}),
        "ni": trader(2019, 4_000, {}),
    }
    simulation = singles(2019, people, ["LONDON"] * 3 + ["NORTHERN_IRELAND"])
    # SI 2020/371 reg 2. £409.89 monthly less 63% of annual profit over the year.
    assert simulation.calculate("universal_credit", 2020)[:3] == pytest.approx(
        [12 * 409.89 - 0.63 * 4_000] * 3, abs=0.01
    )
    for year, expected in {
        2019: [False, True, False, True],
        2020: [False] * 4,
        2021: [True, True, False, True],
        2022: [True] * 4,
    }.items():
        assert simulation.calculate("uc_mif_applies", year).tolist() == expected


def test_first_payment_uses_the_award_before_the_floor_returns():
    people = {
        "ended": trader(2022, 1, {2022: True}),
        "both": trader(2022, 1, {2022: True, 2023: True}),
        "neither": trader(2022, 1, {2022: False}),
    }
    simulation = singles(2022, people, ["SCOTLAND"] * 3)
    # 2023 Act s1 and SI 2023/361 reg 2. Request the later year first.
    assert simulation.calculate(
        "cost_of_living_means_tested_payment", 2023
    ).tolist() == [
        301,
        301 + 300 + 299,
        0,
    ]
    assert simulation.calculate("universal_credit", 2022)[0] == pytest.approx(
        12 * 334.91 - 0.55, abs=0.01
    )
    assert simulation.calculate("universal_credit", 2023)[0] == 0
