"""Made-up families only. Not for merging."""
import pytest

from policyengine_uk import Simulation

Y = 2024


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("entry", [{"is_married": True}, {"is_couple": True}, {"relation_type": "COUPLE"}])
@pytest.mark.parametrize("elder, partner, school, flag", [(19, 17, False, False), (40, 17, False, True), (40, 19, True, True), (40, 25, False, False)])
def test_partner(elder, partner, school, flag, entry, reverse):
    people = {
        "elder": {"age": {Y: elder}, "is_parent": {Y: flag}},
        "partner": {
            "age": {Y: partner},
            "current_education": {Y: "UPPER_SECONDARY" if school else "NOT_IN_EDUCATION"},
            "child_tax_credit_reported": {Y: 3_000},
        },
        "child": {"age": {Y: 1}},
    }
    names = list(people)[::-1] if reverse else list(people)
    simulation = Simulation(
        situation={
            "people": {n: people[n] for n in names},
            "benunits": {"b": {"members": names, "would_claim_uc": {Y: False}, **{k: {Y: v} for k, v in entry.items()}}},
            "households": {"h": {"members": names}},
        }
    )
    assert simulation.calculate("child_tax_credit", Y)[0] == pytest.approx(3_455, abs=15)
