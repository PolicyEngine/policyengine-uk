"""Unmarked miscellaneous income in the older income assessments."""

import numpy as np
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation


def paired_claims(year, wages, pension, initial, increase):
    """Put each claimant next to an otherwise identical one with more income."""
    people, units, homes = {}, {}, {}

    def pair(council="MERTON", region="LONDON", age=40, claim_pc=False, **income):
        for amount in (initial, initial + increase):
            name = f"p{len(people)}"
            person = dict(
                age=age,
                miscellaneous_income=amount,
                in_social_housing=True,
                housing_benefit_reported=1,
                **income,
            )
            people[name] = {k: {year: v} for k, v in person.items()}
            units[name] = {
                "members": [name],
                "would_claim_uc": {year: False},
                "would_claim_pc": {year: claim_pc},
                "would_claim_IS": {year: True},
                "would_claim_council_tax_reduction": {year: True},
            }
            homes[name] = {
                "members": [name],
                "region": {year: region},
                "local_authority": {year: council},
                "tenure_type": {year: "RENT_FROM_COUNCIL"},
                "rent": {year: 9_000},
                "council_tax": {year: 4_000},
            }

    for council in ("MERTON", "KINGSTON_UPON_THAMES", "NEWHAM", "WESTMINSTER"):
        pair(council, employment_income=wages, weekly_hours=20)
    pair("OXFORD", "SOUTH_EAST", employment_income=30_000, weekly_hours=20)
    pair(age=72, state_pension=pension)
    pair(age=80, state_pension=pension, claim_pc=True)
    pair(income_support_reported=1, care_hours=35, would_claim_carers_allowance=False)
    pair(jsa_income_reported=3_000)
    pair(esa_income_reported=3_000)
    return Simulation(situation=dict(people=people, benunits=units, households=homes))


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@settings(max_examples=10, derandomize=True, deadline=None)
@given(
    year=st.sampled_from([2025, 2026]),
    wages=st.integers(12_570, 25_000),
    pension=st.integers(9_000, 16_000),
    initial=st.integers(0, 3_000),
    increase=st.integers(1, 6_000),
)
@example(year=2026, wages=16_000, pension=15_000, initial=0, increase=5_000)
@example(year=2025, wages=13_000, pension=11_000, initial=0, increase=520)
def test_more_miscellaneous_income_never_reduces_assessed_income(
    year, wages, pension, initial, increase
):
    simulation = paired_claims(year, wages, pension, initial, increase)

    def change(variable):
        amounts = simulation.calculate(variable, year)
        return amounts[1::2] - amounts[::2]

    # SPC reg 9 counts these receipts. Savings Credit itself can rise by
    # 60% of additional qualifying income (SPCA s 3 and SPC reg 7).
    for income in (
        "income_support_applicable_income",
        "housing_benefit_applicable_income",
        "pension_credit_income",
        "savings_credit_income",
        "council_tax_reduction_applicable_income",
    ):
        assert np.all(change(income) >= -0.01), income

    for award in (
        "income_support",
        "housing_benefit_entitlement",
        "guarantee_credit",
        "pension_credit",
        "council_tax_reduction",
    ):
        assert np.all(change(award) <= 0.01), award

    # The model screens reported JSA and ESA awards and deducts tariff
    # income only. Neither that income nor the reports change here.
    for benefit in ("jsa_income", "esa_income"):
        np.testing.assert_array_equal(change(f"{benefit}_tariff_income"), 0)
        np.testing.assert_array_equal(change(benefit), 0)
