"""Test Childcare Grant assessment and payment through the model."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def test_child_cost_coverage_change_reaches_final_household_totals():
    """Reg. 45/SFE 2025-26: 85% of GBP5,000 is GBP4,250, below the cap."""
    situation = {
        "people": {
            "person1": {
                "age": {2025: 24},
                "is_parent": {2025: True},
                "current_education": {2025: "TERTIARY"},
                "childcare_grant_full_time_student": {2025: True},
            },
            "person2": {
                "age": {2025: 4},
                "childcare_expenses": {2025: 5_000},
            },
        },
        "benunits": {"benunit": {"members": ["person1", "person2"]}},
        "households": {
            "household": {
                "members": ["person1", "person2"],
                "country": {2025: "ENGLAND"},
            }
        },
    }
    baseline = Simulation(situation=situation)
    # Deliberate diagnostic control, not a claim about a statutory 50% rate:
    # 5,000 * 50% = 2,500; the final aggregates must differ by 1,750.
    fifty_percent_control = Simulation(
        situation=situation,
        scenario=Scenario(
            parameter_changes={"gov.dfe.childcare_grant.coverage_rate": {2025: 0.5}}
        ),
    )

    assert baseline.calculate("childcare_grant_eligible", 2025).tolist() == [
        True,
        False,
    ]
    assert baseline.calculate("childcare_grant", 2025).tolist() == pytest.approx(
        [4_250, 0], abs=0.01
    )
    assert fifty_percent_control.calculate("childcare_grant", 2025).tolist() == (
        pytest.approx([2_500, 0], abs=0.01)
    )
    for variable in ("household_benefits", "gov_spending", "hbai_benefits"):
        difference = baseline.calculate(
            variable, 2025
        ) - fifty_percent_control.calculate(variable, 2025)
        assert difference.tolist() == pytest.approx([1_750], abs=0.01), variable


@pytest.mark.parametrize(
    "child_count, assessed_income, is_income_eligible, award",
    [
        (1, 9_726.99, True, 10_380.24),
        (1, 9_727.00, True, 10_380.24),
        (1, 9_727.01, True, 10_380.23),
        (1, 20_107.22, True, 0.02),
        (1, 20_107.23, True, 0.01),
        (1, 20_107.24, False, 0.00),
        (2, 11_117.99, True, 17_796.48),
        (2, 11_118.00, True, 17_796.48),
        (2, 11_118.01, True, 17_796.47),
        (2, 28_914.46, True, 0.02),
        (2, 28_914.47, True, 0.01),
        (2, 28_914.48, False, 0.00),
    ],
)
def test_assessed_dependants_income_boundaries(
    child_count, assessed_income, is_income_eligible, award
):
    year = 2026
    people = {
        "student": {
            "age": {year: 24},
            "is_parent": {year: True},
            "childcare_grant_full_time_student": {year: True},
            "childcare_grant_student_finance_eligible": {year: True},
            "childcare_grant_assessed_dependants_income": {year: assessed_income},
        }
    }
    for child in range(child_count):
        people[f"child_{child}"] = {
            "age": {year: 4},
            "childcare_expenses": {year: 25_000},
        }
    members = list(people)
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": members}},
            "households": {"home": {"members": members, "country": {year: "ENGLAND"}}},
        },
    )

    assert sim.calculate("childcare_grant_eligible", year).tolist() == (
        [is_income_eligible] + [False] * child_count
    )
    np.testing.assert_array_equal(
        sim.calculate("childcare_grant", year),
        np.array([award] + [0] * child_count, dtype=np.float32),
    )
