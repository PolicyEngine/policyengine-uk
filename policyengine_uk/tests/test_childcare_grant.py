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


def _assessed_student(age, income, *, claims=True):
    return {
        "age": {2026: age},
        "is_parent": {2026: True},
        "childcare_grant_full_time_student": {2026: True},
        "childcare_grant_student_finance_eligible": {2026: True},
        "childcare_grant_assessed_dependants_income": {2026: income},
        "would_claim_childcare_grant": {2026: claims},
    }


def _family_with_childcare_costs(**members):
    people = {
        **members,
        "child": {"age": {2026: 4}, "childcare_expenses": {2026: 20_000}},
    }
    return Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": list(people)}},
            "households": {
                "home": {"members": list(people), "country": {2026: "ENGLAND"}}
            },
        }
    )


def test_second_child_without_charges_changes_the_assessed_balance():
    # SFE 2026/27, pp. 45 and 50–51 (Miriam). The two balances depend on
    # declared need. The model uses age eligibility as a proxy for that count.
    one = _family_with_childcare_costs(student=_assessed_student(24, 15_000))
    two = _family_with_childcare_costs(
        student=_assessed_student(24, 15_000),
        sibling={"age": {2026: 10}, "childcare_expenses": {2026: 0}},
    )
    # Both families have £17,000 of covered charges, above either balance.
    assert one.calculate("childcare_grant_eligible_children", 2026).tolist() == [1]
    assert two.calculate("childcare_grant_eligible_children", 2026).tolist() == [2]
    assert one.calculate("childcare_grant", 2026).tolist() == pytest.approx(
        [5_107.24, 0], abs=0.001
    )
    assert two.calculate("childcare_grant", 2026).tolist() == pytest.approx(
        [13_914.48, 0, 0], abs=0.001
    )


def test_two_assessed_parents_get_half_each_or_one_claims_it_all():
    # SFE 2026/27, pp. 33 and 43. Partners can agree who claims. Where both
    # claim and both assessments count the child, regulation 47(5) halves each
    # grant: £10,380.24 and, at the income limit, one penny.
    both = _family_with_childcare_costs(
        younger=_assessed_student(22, 0),
        older=_assessed_student(30, 20_107.23),
    )
    younger_only = _family_with_childcare_costs(
        younger=_assessed_student(22, 0),
        older=_assessed_student(30, 20_107.23, claims=False),
    )
    assert both.calculate("childcare_grant_eligible", 2026).tolist() == [
        True,
        True,
        False,
    ]
    assert both.calculate("childcare_grant", 2026).tolist() == pytest.approx(
        [5_190.12, 0.005, 0], abs=0.0001
    )
    assert younger_only.calculate("childcare_grant", 2026).tolist() == pytest.approx(
        [10_380.24, 0, 0], abs=0.001
    )


@pytest.mark.parametrize(
    "assessment, expected",
    [(0, 10_380.24), (20_107.23, 0.01), (20_107.24, 0)],
)
def test_single_claimant_keeps_their_own_balance_in_either_order(assessment, expected):
    # Both parents are students of the same age. When the claimant's balance
    # reaches zero, the other parent must not receive a replacement award.
    for order in (("claimant", "partner"), ("partner", "claimant")):
        parents = {
            "claimant": _assessed_student(30, assessment),
            "partner": _assessed_student(30, 0, claims=False),
        }
        sim = _family_with_childcare_costs(**{name: parents[name] for name in order})
        ids = sim.populations["person"].ids
        awards = dict(zip(ids, sim.calculate("childcare_grant", 2026), strict=True))
        assert awards == pytest.approx(
            {"claimant": expected, "partner": 0, "child": 0}, abs=0.001
        )


def test_assessed_grant_keeps_benefit_units_separate():
    # A student without children shares a home with a student and one child.
    # Only the second family has a balance. At £15,000 the excess is £5,273.
    people = {
        "other_student": _assessed_student(30, 0),
        "parent": _assessed_student(24, 15_000),
        "child": {"age": {2026: 4}, "childcare_expenses": {2026: 20_000}},
    }
    people["other_student"]["is_parent"] = {2026: False}
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {
                "other": {"members": ["other_student"]},
                "family": {"members": ["parent", "child"]},
            },
            "households": {
                "home": {"members": list(people), "country": {2026: "ENGLAND"}}
            },
        }
    )
    np.testing.assert_array_equal(
        sim.calculate("childcare_grant_eligible_children", 2026), [0, 1]
    )
    assert sim.calculate("childcare_grant_award_balance", 2026)[
        :2
    ].tolist() == pytest.approx([0, 5_107.24], abs=0.001)
    assert sim.calculate("childcare_grant", 2026).tolist() == pytest.approx(
        [0, 5_107.24, 0], abs=0.001
    )


@pytest.mark.parametrize("income,award", [(-10, 0), (-1, 0), (0, 10_380.24)])
def test_negative_assessments_use_the_household_income_proxy(income, award):
    # The proxy exceeds the one-child limit. An explicit zero assessment
    # qualifies for the maximum even with that same proxy.
    parent = _assessed_student(24, income)
    parent["childcare_grant_household_income"] = {2026: 22_000}
    sim = _family_with_childcare_costs(parent=parent)
    assert sim.calculate("childcare_grant", 2026).tolist() == pytest.approx(
        [award, 0], abs=0.001
    )
