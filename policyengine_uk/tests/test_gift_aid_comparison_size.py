"""The comparison needs gains tax only for households with uncovered gifts."""

from policyengine_uk.tests.test_gift_aid_charge import (
    GIFT,
    WAGES,
    branches_made,
    simulate,
)


def test_only_the_donors_household_needs_gains_tax(monkeypatch):
    couple = [{WAGES: 9_000}, {WAGES: 30_000}]
    donor = [
        {WAGES: 9_000, GIFT: 1_000, "personal_pension_contributions": 400},
        couple[1],
    ]
    sim = simulate(2026, [couple] * 1_000 + [donor], married=True)
    made = branches_made(monkeypatch, sim, "makes_marriage_allowance_election")
    sizes = [
        branch.populations["person"].count
        for name, branch in made
        if name == "uncovered_gifts"
    ]
    # When the donor elects and when neither spouse elects.
    assert sizes == [2, 2]
