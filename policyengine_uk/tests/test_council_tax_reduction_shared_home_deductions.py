"""Shared bills and non-dependant deductions under the 2026 council schemes."""

from hypothesis import given, settings, strategies as st

from policyengine_uk import Simulation

YEAR = 2026


@settings(max_examples=10, derandomize=True, deadline=None)
@given(
    council=st.sampled_from(["MERTON", "OXFORD"]),
    arrangement=st.sampled_from(["two owners", "three owners", "spouse", "co-tenant"]),
    bill=st.integers(300, 4_000),
    weekly_pay=st.integers(0, 800),
    lodger=st.booleans(),
    residence=st.sampled_from(
        ["EVERY_JOINT_OCCUPIER", "HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"]
    ),
)
def test_shared_home_deductions(
    council, arrangement, bill, weekly_pay, lodger, residence
):
    couple = arrangement in ("spouse", "co-tenant")
    people = {}
    families = {}
    for i in range(2 if arrangement == "two owners" else 3):
        name = f"resident_{i}"
        people[name] = {
            "age": {YEAR: 45 + i},
            "is_household_head": {YEAR: i == 0},
            "is_claimant_or_partner": {YEAR: True},
            "council_tax_reduction_liable_person": {YEAR: True},
            "is_liable_for_household_rent": {
                YEAR: couple and (i != 2 or arrangement == "co-tenant")
            },
        }
        if i == 2 and couple:
            families["resident_0"]["members"].append(name)
        else:
            families[name] = {
                "members": [name],
                "would_claim_council_tax_reduction": {YEAR: True},
                "would_claim_uc": {YEAR: False},
            }
    people["adult"] = {
        "age": {YEAR: 25},
        "is_claimant_or_partner": {YEAR: True},
        "council_tax_reduction_liable_person": {YEAR: False},
        "employment_income": {YEAR: weekly_pay * 52},
        "weekly_hours": {YEAR: 35 if weekly_pay else 0},
        "pays_rent_to_householder": {YEAR: lodger},
        "householder_rent_agreement_type": {
            YEAR: "COMMERCIAL" if lodger else "UNKNOWN"
        },
    }
    families["adult"] = {
        "members": ["adult"],
        "would_claim_uc": {YEAR: False},
        "non_dependant_normally_resides_with": {YEAR: residence},
    }
    home = {
        "members": list(people),
        "country": {YEAR: "ENGLAND"},
        "local_authority": {YEAR: council},
        "council_tax": {YEAR: bill},
        "savings": {YEAR: 0},
    }
    sim = Simulation(
        situation={"people": people, "benunits": families, "households": {"home": home}}
    )
    awards = sim.calculate(f"{council.lower()}_council_tax_reduction", YEAR)
    deductions = sim.calculate(
        f"{council.lower()}_council_tax_reduction_non_dep_deductions", YEAR
    )
    # Merton para 30(1)-(2) and Oxford para 43 set the same weekly rates.
    rate = 5.20
    for threshold, amount in [(279, 10.60), (485, 13.30), (605, 15.95)]:
        if weekly_pay >= threshold:
            rate = amount
    assert awards.sum() <= bill + 0.01
    assert deductions.sum() <= 52 * rate + 0.01
    assert (deductions >= 0).all()
