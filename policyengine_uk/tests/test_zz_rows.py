import pytest

from policyengine_uk import Simulation


def test_table():
    parent = {"age": 45, "employment_income": 12_000}
    c = {"age": 18, "care_hours": 21}
    rows = {
        "regular 21h": [parent, c],
        "weeks 9": [parent, {**c, "young_carer_grant_care_weeks": 9}],
        "claim": [parent, {**c, "young_carer_grant_carer_benefit_bar": "CLAIM"}],
        "clear": [parent, {**c, "young_carer_grant_carer_benefit_bar": "CLEAR"}],
        "35h claims": [parent, {**c, "care_hours": 35}],
        "35h no claim": [
            parent,
            {**c, "care_hours": 35, "would_claim_carers_allowance": False},
        ],
        "no care entered": [parent, {"age": 18}],
        "siblings": [parent, c, {**c, "age": 16}],
        "siblings, one": [
            parent,
            c,
            {**c, "age": 16, "cares_for_severely_disabled_person": False},
        ],
        "19": [parent, {**c, "age": 19}],
        "20": [parent, {**c, "age": 20}],
        "alone 18": [c],
    }
    out = []
    for year in (2020, 2025, 2026):
        for name, members in rows.items():
            s = Simulation(situation={"people": {"a": {"age": {year: 30}}}})
            known = s.tax_benefit_system.variables
            people = {
                f"p{i}": {k: {year: v} for k, v in m.items() if k in known}
                for i, m in enumerate(members)
            }
            s = Simulation(
                situation={
                    "people": people,
                    "benunits": {"b": {"members": list(people)}},
                    "households": {
                        "h": {"members": list(people), "region": {year: "SCOTLAND"}}
                    },
                }
            )
            net = s.calculate("household_net_income", year)[0]
            grant = (
                s.calculate("young_carer_grant", year).tolist()
                if "young_carer_grant" in known
                else "none"
            )
            out.append(f"ROW {year} | {name} | {net:.2f} | {grant}")
    pytest.fail("\n" + "\n".join(out))
