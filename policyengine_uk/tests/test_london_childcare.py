"""Merton 2026–27, paragraphs 52, 57 and 58 and Schedule 7 paragraph 18."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def merton(people, reform=None):
    members = list(people)
    return Simulation(
        situation={
            "people": {
                name: {key: {2026: value} for key, value in inputs.items()}
                for name, inputs in people.items()
            },
            "benunits": {
                "family": {
                    "members": members,
                    "would_claim_uc": {2026: False},
                    "would_claim_council_tax_reduction": {2026: True},
                }
            },
            "households": {
                "home": {
                    "members": members,
                    "region": {2026: "LONDON"},
                    "local_authority": {2026: "MERTON"},
                    "council_tax": {2026: 1500},
                }
            },
        },
        reform=reform,
    )


@pytest.mark.parametrize(
    "profit,extra", [(2429.19, 0), (2429.20, 889.20), (2429.21, 889.20)]
)
def test_selected_partner_component_counts_in_both_childcare_tests(profit, extra):
    # A past claim with a work decision gives a component without current ESA.
    # Earnings must cover 52 x (20 + 17.10) + 500 = 2,429.20.
    sim = merton(
        {
            "worker": dict(age=40, self_employment_income=profit, weekly_hours=30),
            "partner": dict(
                age=42,
                had_main_phase_esa_claim=True,
                receives_limited_capability_for_work_credits=True,
                uc_limited_capability_for_work=True,
            ),
            "child": dict(age=5, childcare_expenses=500),
        }
    )
    assert sim.calculate("council_tax_reduction_esa_component", 2026)[
        1
    ] == pytest.approx(52 * 37.95, abs=0.01)
    assert sim.calculate("council_tax_reduction_working_age_earnings_disregard", 2026)[
        0
    ] == pytest.approx(1040 + extra, abs=0.01)
    assert sim.calculate("council_tax_reduction_working_age_childcare_deduction", 2026)[
        0
    ] == pytest.approx(500, abs=0.01)


def test_excluded_basic_income_does_not_increase_tax_on_pay_before_childcare():
    switch = "gov.contrib.ubi_center.basic_income.interactions."
    span = "2026-01-01.2026-12-31"
    sim = merton(
        {
            "parent": dict(
                age=35, employment_income=19000, weekly_hours=25, basic_income=14000
            ),
            "child": dict(age=3, childcare_expenses=9000),
        },
        reform={
            switch + "include_in_means_tests": {span: False},
            switch + "include_in_taxable_income": {span: True},
        },
    )
    # Only £6,430 of pay bears tax and Class 1 for this assessment.
    income = 19000 - 1286 - 514.40 - 52 * (25 + 17.10) - 9000
    assert sim.calculate("council_tax_reduction_applicable_income", 2026)[
        0
    ] == pytest.approx(income, abs=0.01)


@pytest.mark.parametrize("eligible", [-0.01, 0, 0.01])
def test_no_spending_on_older_child_cannot_activate_parent_charges(eligible):
    sim = merton(
        {
            "parent": dict(
                age=40,
                self_employment_income=2600,
                private_pension_income=9900,
                weekly_hours=16,
                childcare_expenses=500,
            ),
            "child": dict(
                age=15.5, council_tax_reduction_eligible_childcare_expenses=eligible
            ),
        }
    )
    # No eligible child charges after the spending cap. The parent's care
    # is outside the age test. Income is 2,600 + 9,900 - 52 x (25 + 17.10).
    award = 1500 - 0.2 * (10310.80 - 52 * (95.55 + 87.88))
    assert sim.calculate("council_tax_reduction", 2026)[0] == pytest.approx(
        award, abs=0.01
    )
