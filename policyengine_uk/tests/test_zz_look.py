import pytest
from policyengine_uk import Simulation

CASES = [
    (2015, {"age": 30, "employment_income": 11830}, "LIGHT_TOUCH"),
    (2015, {"age": 20, "is_apprentice": True, "employment_income": 4300}, "LIGHT_TOUCH"),
    (2016, {"age": 22, "employment_income": 12192}, "LIGHT_TOUCH"),
    (2016, {"age": 20, "is_apprentice": True, "employment_income": 5200}, "LIGHT_TOUCH"),
    (2023, {"age": 30, "uc_expected_hours": 16.3, "employment_income": 8820}, "NO_REQUIREMENTS"),
    (2026, {"age": 30, "uc_expected_hours": 27.38, "employment_income": 18084}, "NO_REQUIREMENTS"),
]


@pytest.mark.parametrize("year,person,group", CASES)
def test_report(year, person, group):
    s = Simulation(
        situation={
            "people": {"p": {k: {year: v} for k, v in person.items()}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "rent": {year: 7800},
                    "tenure_type": {year: "RENT_FROM_COUNCIL"},
                    "region": {year: "NORTH_EAST"},
                }
            },
        }
    )
    assert s.calculate("universal_credit", year)[0] > 0
    assert str(s.calculate("uc_work_related_group", year)[0]).split(".")[-1] == group
