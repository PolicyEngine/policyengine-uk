"""Made-up households: two small tables. Fails on purpose, to print them."""

import pytest

from policyengine_uk import Simulation


def test_last():
    out = []
    for year in (2010, 2014, 2016):
        s = {
            "people": {"a": {"age": {year: 30}, "student_loan_plan": {year: "PLAN_1"}}},
            "benunits": {"b": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "region": {year: "LONDON"}}},
        }
        try:
            value = Simulation(situation=s).calculate("plan_1_interest_rate", year)[0]
            out.append(f"{year} plan 1 rate {value:.6f}")
        except Exception as error:
            out.append(f"{year} plan 1 rate {type(error).__name__} {str(error)[:120]}")
    for pay in (24000, 25140, 60000):
        for flag in (False, True):
            s = {
                "people": {
                    "a": {
                        "age": {2025: 66},
                        "date_of_birth": {2025: 19591003},
                        "employment_income": {2025: pay},
                        "is_full_year_category_a_director": {2025: flag},
                    }
                },
                "benunits": {"b": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "region": {2025: "LONDON"}}},
            }
            value = Simulation(situation=s).calculate("ni_class_1_employee", 2025)[0]
            out.append(f"2025 66 on 3 Oct, director {flag}, {pay}: {value:.2f}")
    pytest.fail("\n" + "\n".join(out), pytrace=False)
