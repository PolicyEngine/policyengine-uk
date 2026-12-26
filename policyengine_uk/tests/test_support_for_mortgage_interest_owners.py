"""SMI limits and deductions belong to the individual owner family."""

import pytest
from policyengine_uk import Simulation

SMI = "support_for_mortgage_interest_"


def loans(families, homes, year=2026, region="SOUTH_EAST"):
    people, units, households = {}, {}, {}
    for name, age, debt, person, family in families:
        people[name] = {
            key: {year: value} for key, value in dict(age=age, **person).items()
        }
        units[name] = {
            "members": [name],
            "would_claim_uc": {year: name == "uc"},
            "would_claim_pc": {year: age >= 65},
            "would_claim_housing_benefit": {year: False},
            SMI + "loan_capital": {year: debt},
            **{key: {year: value} for key, value in family.items()},
        }
    for members in homes:
        households[members[0]] = {
            "members": members,
            "region": {year: region},
            "tenure_type": {year: "OWNED_WITH_MORTGAGE"},
            "mortgage_debt": {year: 200_000},
        }
    sim = Simulation(
        situation=dict(people=people, benunits=units, households=households)
    )
    return sim.calculate(SMI + "loan", year).tolist()


UC = ("uc", 40, 200_000, {}, {})
PC = ("pc", 75, 200_000, {}, {SMI + "higher_limit_override": 1})


def test_retained_limit_does_not_change_another_household():
    # 3.66% of £200,000 for each, whether simulated alone or together.
    assert loans([UC], [["uc"]]) == [7320]
    assert loans([PC], [["pc"]]) == [7320]
    assert loans([UC, PC], [["uc"], ["pc"]]) == [7320, 7320]
