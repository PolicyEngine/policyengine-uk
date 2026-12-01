import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize(
    "benefit, expected", [("jsa_income", 1_600), ("universal_credit", 600)]
)
def test_newham_disregards_capital_for_award_holders_in_2025(benefit, expected):
    year = 2025
    people = {name: {"age": {year: 40}} for name in ("first", "second")}
    benunits = {
        name: {
            "members": [name],
            benefit: {year: 1_000},
            "would_claim_uc": {year: False},
            "uc_assessable_capital": {year: capital},
            "uc_deductions": {year: 0},
            "uc_maximum_amount": {year: 5_000},
            "uc_earned_income_before_work_allowance": {year: 8_000},
            "uc_unearned_income": {year: 0},
        }
        for name, capital in (("first", 0), ("second", 7_000))
    }
    households = {
        name: {
            "members": [name],
            "country": {year: "ENGLAND"},
            "local_authority": {year: "NEWHAM"},
            "council_tax": {year: 2_000},
            "savings": {year: capital},
        }
        for name, capital in (("first", 0), ("second", 7_000))
    }
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    without_capital, with_capital = sim.calculate("council_tax_reduction", year)
    assert without_capital == pytest.approx(expected)
    assert with_capital == pytest.approx(without_capital)
