"""Welsh childcare changes final cash and stays local to the applicant family."""

import numpy as np
import pytest

from policyengine_uk import Simulation


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2021
LIABILITY = 1800
PREFIX = "council_tax_reduction_working_age_"


def native_families(child_tax_credits, *, charges=9000):
    """External CTC receipts; all CTR premises remain calculated facts."""
    people, benunits, households = {}, {}, {}
    for index, credit in enumerate(child_tax_credits):
        parent, child = f"parent_{index}", f"child_{index}"
        members = [parent, child]
        people[parent] = {
            "age": {YEAR: 35},
            "employment_income": {YEAR: 7800},
            "weekly_hours": {YEAR: 16},
            "spousal_maintenance_income": {YEAR: 10500},
            "council_tax_benefit_reported": {YEAR: 100},
        }
        people[child] = {
            "age": {YEAR: 8},
            "childcare_expenses": {YEAR: charges},
        }
        benunits[f"benunit_{index}"] = {
            "members": members,
            "would_claim_uc": {YEAR: False},
            "would_claim_tfc": {YEAR: False},
            "working_tax_credit": {YEAR: 0},
            "child_tax_credit": {YEAR: credit},
        }
        households[f"household_{index}"] = {
            "members": members,
            "region": {YEAR: "WALES"},
            "country": {YEAR: "WALES"},
            "council_tax": {YEAR: LIABILITY},
            "savings": {YEAR: 0},
        }
    return {"people": people, "benunits": benunits, "households": households}


def values(simulation, name):
    return np.asarray(simulation.calculate(name, YEAR))


def assert_native_premises(simulation, count, charges):
    np.testing.assert_array_equal(
        values(simulation, "weekly_hours"), np.tile([16, 0], count)
    )
    np.testing.assert_array_equal(
        values(simulation, "is_council_tax_reduction_applicant_or_partner"),
        np.tile([True, False], count),
    )
    for name in (
        "is_council_tax_reduction_lone_parent",
        "council_tax_reduction_devolved_working_age",
    ):
        np.testing.assert_array_equal(values(simulation, name), [True] * count)
    for name in ("has_universal_credit", "passported"):
        np.testing.assert_array_equal(
            values(simulation, PREFIX + name), [False] * count
        )
    for name, amount in (
        ("earned_income", 7800),
        ("earnings_disregard", 1300),
        ("childcare_deduction", charges),
        ("applicable_amount", 8525.40),
    ):
        np.testing.assert_allclose(
            values(simulation, PREFIX + name), [amount] * count, atol=0.01, rtol=0
        )


def test_remaining_childcare_increases_final_ctr_by_its_twenty_percent_taper():
    """Sch 6 para 20 and reg 25: 2,500 less income raises CTR by 500."""
    covered = Simulation(situation=native_families([3000], charges=6500))
    shortfall = Simulation(situation=native_families([3000], charges=9000))
    assert_native_premises(covered, 1, 6500)
    assert_native_premises(shortfall, 1, 9000)

    covered_award = values(covered, "council_tax_reduction")
    shortfall_award = values(shortfall, "council_tax_reduction")
    for award in (covered_award, shortfall_award):
        assert np.all(award > 0)
        assert np.all(award < LIABILITY)
    # This independent cash delta cancels the unchanged applicable amount.
    # It reaches the final award, beyond just the new income calculation.
    np.testing.assert_allclose(
        shortfall_award - covered_award, [500], atol=0.01, rtol=0
    )
    np.testing.assert_allclose(
        values(covered, PREFIX + "applicable_income"), [12720], atol=0.01, rtol=0
    )
    np.testing.assert_allclose(
        values(shortfall, PREFIX + "applicable_income"), [10220], atol=0.01, rtol=0
    )


def test_childcare_tax_credit_pool_is_local_in_a_mixed_welsh_vector():
    """Other families' CTC cannot pay this applicant's remaining charges."""
    credits = [3000, 0, 1000]
    combined = Simulation(situation=native_families(credits))
    assert_native_premises(combined, len(credits), 9000)

    expected_income = [10220, 9720, 9720]
    expected_award = [1461.08, 1561.08, 1561.08]
    np.testing.assert_allclose(
        values(combined, PREFIX + "applicable_income"),
        expected_income,
        atol=0.01,
        rtol=0,
    )
    np.testing.assert_allclose(
        values(combined, "council_tax_reduction"),
        expected_award,
        atol=0.01,
        rtol=0,
    )
    # Each vector entry must also equal its own complete isolated claim.
    for index, credit in enumerate(credits):
        isolated = Simulation(situation=native_families([credit]))
        for name in (PREFIX + "applicable_income", "council_tax_reduction"):
            np.testing.assert_allclose(
                values(combined, name)[index : index + 1],
                values(isolated, name),
                atol=0.01,
                rtol=0,
            )
