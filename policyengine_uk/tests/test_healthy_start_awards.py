import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.programs import load_registry


@pytest.mark.parametrize(
    (
        "mother_age",
        "infant_is_uc_dependant",
        "expected_entitlement",
        "expected_payment",
    ),
    [
        (18, False, [0, 241.80, 0], [0, 241.80, 0]),
        (18, True, [0, 241.80, 241.80], [0, 483.60, 0]),
        (15, False, [0, 0, 241.80], [0, 241.80, 0]),
    ],
)
def test_young_mother_and_infant_qualify_through_grandmothers_uc(
    mother_age, infant_is_uc_dependant, expected_entitlement, expected_payment
):
    sim = Simulation(
        situation={
            "people": {
                "grandmother": {
                    "age": {2026: 58},
                    "is_uc_claimant": {2026: True},
                    "is_claimant_or_partner": {2026: True},
                    "is_council_tax_reduction_applicant_or_partner": {2026: True},
                },
                "mother": {
                    "age": {2026: mother_age},
                    "is_parent": {2026: True},
                    "gender": {2026: "FEMALE"},
                    "is_uc_claimant": {2026: False},
                    "is_claimant_or_partner": {2026: False},
                    "is_child_or_qualifying_young_person_for_universal_credit": {
                        2026: True
                    },
                },
                "infant": {
                    "age": {2026: 0},
                    "is_child_or_qualifying_young_person_for_universal_credit": {
                        2026: infant_is_uc_dependant
                    },
                },
            },
            "benunits": {
                "family": {
                    "members": ["grandmother", "mother", "infant"],
                    "universal_credit": {2026: 1000},
                    "pension_credit": {2026: 0},
                    "child_benefit": {2026: 0},
                },
            },
            "households": {
                "home": {
                    "members": ["grandmother", "mother", "infant"],
                    "local_authority": {2026: "OXFORD"},
                }
            },
        }
    )
    np.testing.assert_allclose(
        sim.calculate("healthy_start_entitlement", 2026),
        expected_entitlement,
        atol=0.01,
    )
    np.testing.assert_allclose(
        sim.calculate("healthy_start_vouchers", 2026), expected_payment, atol=0.01
    )
    np.testing.assert_array_equal(
        sim.calculate(
            "oxford_council_tax_reduction_universal_credit_other_income", 2026
        ),
        [0],
    )


def test_mother_claims_both_awards_for_an_infant_with_joint_uc_claimants():
    sim = Simulation(
        situation={
            "people": {
                "mother": {
                    "age": {2026: 30},
                    "gender": {2026: "FEMALE"},
                    "is_parent": {2026: True},
                },
                "father": {"age": {2026: 35}},
                "infant": {"age": {2026: 0}},
            },
            "benunits": {
                "family": {
                    "members": ["mother", "father", "infant"],
                    "universal_credit": {2026: 1000},
                    "pension_credit": {2026: 0},
                }
            },
            "households": {
                "home": {
                    "members": ["mother", "father", "infant"],
                    "region": {2026: "LONDON"},
                }
            },
        }
    )
    np.testing.assert_allclose(
        sim.calculate("healthy_start_vouchers", 2026), [483.60, 0, 0], atol=0.01
    )


@pytest.mark.parametrize(
    ("income_at_award", "estimated_income", "entitlement"),
    [
        (16_190, 16_190.01, 221),
        (16_190.01, 16_190, 0),
        (None, 16_190, 221),
        (16_700, 16_000, 0),
    ],
    ids=[
        "reported-at-cap",
        "reported-over-cap",
        "estimated-income-fallback",
        "reported-investment-income",
    ],
)
def test_child_tax_credit_uses_income_at_award(
    income_at_award, estimated_income, entitlement
):
    sim = Simulation(
        situation={
            "people": {"parent": {"age": {2024: 35}}, "child": {"age": {2024: 3}}},
            "benunits": {
                "family": {
                    "members": ["parent", "child"],
                    "child_tax_credit": {2024: 100},
                    "tax_credits_current_year_income": {2024: estimated_income},
                    "working_tax_credit": {2024: 0},
                    "universal_credit": {2024: 0},
                    "pension_credit": {2024: 0},
                    "income_support": {2024: 0},
                    "claimant_or_partner_jsa_income": {2024: 0},
                }
            },
        }
    )
    if income_at_award is not None:
        sim.set_input("healthy_start_ctc_income_at_award", 2024, [income_at_award])
    np.testing.assert_allclose(
        sim.calculate("healthy_start_entitlement", 2024), [0, entitlement], atol=0.01
    )


def test_registry_describes_the_annual_earnings_approximation():
    sim = Simulation(
        situation={
            "people": {
                "parent": {"age": {2026: 35}, "employment_income": {2026: 6000}},
                "child": {"age": {2026: 2}},
            },
            "benunits": {
                "family": {
                    "members": ["parent", "child"],
                    "universal_credit": {2026: 1000},
                    "pension_credit": {2026: 0},
                }
            },
        }
    )
    # The annual proxy exceeds £408. At £409 in the latest completed period
    # and £408 in its predecessor, regulations 3(8)–(10) give eight weeks.
    np.testing.assert_array_equal(sim.calculate("healthy_start_vouchers", 2026), [0, 0])
    support_with_actual_assessment_periods = 8 * 4.65
    assert support_with_actual_assessment_periods == pytest.approx(37.20)
    healthy_start = next(
        p for p in load_registry()["programs"] if p["id"] == "healthy_start"
    )
    assert healthy_start["notes"] == (
        "Annualised estimate of food support under fixed household circumstances. "
        "Data-built simulations use reported awards."
    )
