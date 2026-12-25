"""Throwaway check of the description's figures. Not part of any change."""

import pytest

from policyengine_uk import Simulation

STUDENT = {
    "age": 40,
    "is_parent": True,
    "current_education": "TERTIARY",
    "childcare_grant_full_time_student": True,
}


def run(student=None, partner=None, child=None, year=2026):
    people = {"s": {**STUDENT, **(student or {})}}
    if partner:
        people["p"] = {"age": 40, **partner}
    people["c"] = {"age": 3, **(child or {})}
    names = list(people)
    s = Simulation(
        situation={
            "people": {
                n: {k: {year: v} for k, v in p.items()} for n, p in people.items()
            },
            "benunits": {"b": {"members": names}},
            "households": {"h": {"members": names, "country": {year: "ENGLAND"}}},
        }
    )
    return [
        float(s.calculate(v, year)[0])
        for v in (
            "adult_dependants_grant",
            "childcare_grant",
            "parents_learning_allowance",
        )
    ]


NIL = {"childcare_grant_assessed_dependants_income": 0}
OTHER = {"adult_dependants_grant_has_other_adult_dependant": True}


@pytest.mark.parametrize(
    "inputs, expected",
    [
        (({}, {"employment_income": 12_746}), [1_545, 0, 2_024]),
        (({}, {"employment_income": 17_000}), [0, 0, 979]),
        (({"employment_income": 50_000},), [0, 0, 2_024]),
        (({"savings_interest_income": 50_000},), [0, 0, 985]),
        (
            ({"dividend_income": 50_000}, None, {"childcare_expenses": 12_000}),
            [0, 0, 985],
        ),
        (
            ({"dividend_income": 50_000, **NIL}, None, {"childcare_expenses": 12_000}),
            [0, 10_200, 2_024],
        ),
        (
            ({"dividend_income": 100_000, **NIL}, None, {"childcare_expenses": 15_000}),
            [0, 10_380.24, 2_024],
        ),
        (({"savings_interest_income": 70_000, **OTHER},), [215, 0, 2_024]),
    ],
)
def test_body(inputs, expected):
    assert run(*inputs) == pytest.approx(expected, abs=0.01)
