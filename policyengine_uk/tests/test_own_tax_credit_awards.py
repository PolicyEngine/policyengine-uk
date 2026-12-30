"""Tax Credits Act 2002 ss 3 and 8, SI 2002/2007 reg 3 Rule 4."""

import pytest

from policyengine_uk import Simulation


def families(*units, year=2024, reverse=False, **options):
    situation = {"people": {}, "benunits": {}, "households": {}}
    for index, unit in enumerate(units):
        members = []
        for number, facts in enumerate(reversed(unit) if reverse else unit):
            name = f"person_{index}_{number}"
            members.append(name)
            situation["people"][name] = {
                key: {year: value} for key, value in facts.items()
            }
        situation["benunits"][f"unit_{index}"] = {
            "members": members,
            "would_claim_uc": {year: False},
            **{key: {year: value} for key, value in options.items()},
        }
        situation["households"][f"home_{index}"] = {
            "members": members,
            "region": {year: "LONDON"},
            "tenure_type": {year: "OWNED_OUTRIGHT"},
        }
    return Simulation(situation=situation)


def student(**reports):
    return {
        "age": 18,
        "current_education": "UPPER_SECONDARY",
        "weekly_hours": 16,
        "is_disabled_for_benefits": True,
        **reports,
    }


WORKER = {"age": 35, "weekly_hours": 30}
CHILD = {"age": 8, "date_of_birth": 20160405}


def test_student_cannot_claim_for_parent():
    sim = families(
        [WORKER, student(working_tax_credit_reported=3000)],
        [WORKER, student(child_tax_credit_reported=3000), CHILD],
    )
    assert sim.calculate("working_tax_credit", 2024).tolist() == [0, 0]
    assert sim.calculate("child_tax_credit", 2024).tolist() == [0, 0]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("credit", ["working", "child"])
def test_either_owner_can_report(credit, reverse):
    report = f"{credit}_tax_credit_reported"
    partner = {"age": 33}
    units = [
        [WORKER, partner, {**CHILD, report: amount}]
        for amount in (-0.01, 0, 0.01, 3000)
    ]
    for owner in (0, 1):
        unit = [WORKER.copy(), partner.copy(), CHILD]
        unit[owner][report] = 0.01
        unit[1 - owner][report] = -1
        units.append(unit)
    sim = families(*units, reverse=reverse, claims_all_entitled_benefits=False)
    code = "WTC" if credit == "working" else "CTC"
    expected = [False] * 4 + [True, True]
    for variable in (f"would_claim_{code}", f"is_{code}_eligible"):
        assert sim.calculate(variable, 2024).tolist() == expected
    # Daily rates rounded up to pennies, 365 days, no withdrawal.
    amount = 5956.8000 if credit == "working" else 4004.0500
    assert sim.calculate(f"{credit}_tax_credit", 2024).tolist() == pytest.approx(
        [0] * 4 + [amount, amount], abs=0.01
    )
