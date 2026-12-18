"""A scheme-specific disregard can be zero for one partner and omitted for the other."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
YEAR = 2026
SCHEMES = ("housing_benefit", "council_tax_reduction")


def couple(pc_disregard=0, **first_overrides):
    people = {}
    for index, name in enumerate(("claimant", "partner"), start=1):
        people[name] = {
            "person_id": {YEAR: index},
            "age": {YEAR: 72},
            "state_pension": {YEAR: 4_000},
            "miscellaneous_income": {YEAR: 520},
            "part_2_capital_income": {YEAR: 520},
            "part_2_capital_value": {YEAR: 6_000},
            "part_2_capital_income_disregarded": {YEAR: pc_disregard},
        }
    people["claimant"].update(
        {key: {YEAR: value} for key, value in first_overrides.items()}
    )
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": list(people),
                    "benunit_id": {YEAR: 1},
                    "would_claim_pc": {YEAR: False},
                    "would_claim_uc": {YEAR: False},
                }
            },
            "households": {
                "home": {"members": list(people), "household_id": {YEAR: 1}}
            },
        }
    )


@pytest.mark.parametrize("scheme", SCHEMES)
def test_omitted_disregard_adds_zero_to_exports_and_benunit_sums(scheme):
    amount = f"part_2_capital_income_disregarded_for_{scheme}"
    sim = couple(**{amount: 0})
    # The combined £12,000 exceeds £10,000, so both £520 receipts count.
    assert sim.calculate(f"{scheme}_applicable_income", YEAR).tolist() == [9_040]
    exported = sim.to_input_dataframe()[f"{amount}__{YEAR}"].tolist()
    total = sim.calculate(amount, YEAR, map_to="benunit").tolist()
    assert (exported, total) == ([0, 0], [0])


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("pc_disregard", [0, 520])
def test_explicit_zero_and_partner_fallback_survive_round_trip(scheme, pc_disregard):
    amount = f"part_2_capital_income_disregarded_for_{scheme}"
    flag = f"{amount}_supplied"
    original = couple(pc_disregard, **{amount: 0, flag: True})
    frame = original.to_input_dataframe()
    for sim in (original, Simulation(dataset=frame)):
        exported = sim.to_input_dataframe()
        assert exported[f"{amount}__{YEAR}"].tolist() == [0, 0]
        assert exported[f"{flag}__{YEAR}"].tolist() == [True, False]
        assert sim.calculate(amount, YEAR, map_to="benunit").tolist() == [0]
        # Only the partner uses the Pension Credit disregard.
        assert sim.calculate(f"{scheme}_applicable_income", YEAR).tolist() == [
            9_040 - pc_disregard
        ]
