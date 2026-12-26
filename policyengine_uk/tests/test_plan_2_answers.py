"""Unanswered Plan 2 questions preserve the previous estimate per person."""

import hashlib
from io import BytesIO

import pandas as pd
import pytest

from policyengine_uk import Simulation

QUESTION = "is_in_plan_2_course_period"
RATE = "student_loan_interest_rate"

# Exact little-endian float32 rates from main 3099b82e2, £0 to £80k by £1k.
# These fingerprints check compatibility only. Legal examples below use hand sums.
MAIN = {
    2015: "bec749dcee12109cd6998d5569fa9282da0a443ee32150fd5dfbb2a9c1d5e89c",
    2016: "943309dcab77fc31555ae5bdcef50d180f20636596d91a16bd32c94f162650fc",
    2017: "63fbebe670d9c54a51e3bbc8d8da3e12901e2648b10a8d5894af102fc89fb5a4",
    2018: "da0a8a78d84469266bf693046422e4286bd488bc646c2f367049695603d23647",
    2019: "7dbef534697379d240b0f6c00ebfd376fe07003d47e845df163451312336881e",
    2020: "9cc4feba85397293579284e868c86de09c37bfa928afe9f6537fcc48af578067",
    2021: "7c353b03106da7842adc99a1111d6fcdbee1f377f2f5b209ed7b000b0879d7f9",
    2022: "7eef9041dfe65f13412719427a6d6bce4412a78f9db9b6267f1791793b25a0e2",
    2023: "b7f18c6cba5cdfe95c4b8192db3eddbd3c28dbe51e192d7fb355b914a5bcb000",
    2024: "e406cb235b78fe7c1154a41895738b8432b51417e4b4b15f83ac9eaeadd5b0a4",
    2025: "6d6a005a045717b99b9909fa56dc2836c8c4590d87e1a729dc3f25c627e2199f",
    2026: "ba3430bf5f908dbd525133f68a1d9daa9d39f590f7485a3e3685f00a6daca994",
    2027: "70d804f4b278232a95fc28bbfba51eea9fad587f5b45e383cb3d24848bcd1794",
    2028: "c9a1d9f25b31b0bd66e765840df8abba13bc2318742e4715c2ce430f2f4bb191",
    2029: "6eef71776c78ac84a83e2b55a148eddaff3048c89ada53b8f92e9ae418b2efcc",
    2030: "1889c20e8bb7661e7ee644b47a252f2bbd84574057cacb9650cdf52acabd28f6",
}


def simulation(year, pay, answers):
    people = {}
    for i, amount in enumerate(pay):
        person = {
            "age": {year: 38},
            "student_loan_plan": {year: "PLAN_2"},
            "employment_income": {year: amount},
        }
        if i in answers:
            person[QUESTION] = {year: answers[i]}
        people[str(i)] = person
    groups = {name: {"members": [name]} for name in people}
    return Simulation(situation=dict(people=people, benunits=groups, households=groups))


@pytest.mark.parametrize("year", MAIN)
def test_unanswered_matches_main_exactly(year):
    sim = simulation(year, range(0, 80_001, 1_000), {})
    rates = sim.calculate(RATE, year)
    assert hashlib.sha256(rates.astype("<f4").tobytes()).hexdigest() == MAIN[year]


@pytest.mark.parametrize(
    "year,pay,yes,no,unknown",
    [
        (2015, 25_000, 4.566667, 1.566667, 1.566667 + 3 * 4000 / 28130),
        (2025, 49_130, 6.658333, 3.658333 + 3 * 20660 / 22775, 6.658333),
        (
            2026,
            43_480.70,
            (5 * 6.2 + 7 * 6) / 12,
            3.725 + 3 * 14095.70 / 23500,
            (5 * (3.2 + 3 * 14095.70 / 21860) + 7 * 6) / 12,
        ),
    ],
)
def test_all_three_answers(year, pay, yes, no, unknown):
    sim = simulation(year, [pay] * 3, {0: True, 1: False})
    assert 100 * sim.calculate(RATE, year) == pytest.approx(
        [yes, no, unknown], abs=1e-5
    )


def test_one_no_survives_clone_branch_and_saved_input_frame():
    sim = simulation(2025, [49_130, 49_130], {0: False})
    frame = sim.to_input_dataframe()
    frame.attrs["policyengine_uk.data_year"] = 2025
    for name in ("person_id", "person_benunit_id", "person_household_id"):
        frame[f"{name}__2025"] = [1, 2]
    saved = BytesIO()
    frame.to_pickle(saved)
    saved.seek(0)
    restored = Simulation(dataset=pd.read_pickle(saved))
    for variant in (sim.clone(), sim.get_branch("child"), restored, sim):
        assert 100 * variant.calculate(RATE, 2025) == pytest.approx(
            [3.658333 + 3 * 20660 / 22775, 6.658333], abs=1e-5
        )
