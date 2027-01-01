"""UC regulation 33 and Student Support regulations 42 and 45."""

import pytest

from policyengine_uk import Simulation


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "region, own, foster, dependent, uc, grant, claim",
    [
        ("LONDON", 0, 20_800, None, 0, 0, True),
        ("LONDON", 0, 5_200, None, 0, 0, True),
        ("LONDON", 5_200, 0, None, 4_420, 0, True),
        ("LONDON", 20_800, 0, None, 12_853.08, 0, True),
        ("LONDON", 0, 20_800, True, 0, 17_680, True),
        ("LONDON", 0, 5_200, False, 0, 0, True),
        # Regulations 42 and 45: 85% of £0 qualifying charges, even without UC.
        ("LONDON", 0, 5_200, None, 0, 0, False),
        ("WALES", 0, 20_800, None, 0, 0, True),
        ("SCOTLAND", 0, 20_800, None, 0, 0, True),
        ("NORTHERN_IRELAND", 0, 20_800, None, 0, 0, True),
    ],
)
def test_foster_charges(reverse, region, own, foster, dependent, uc, grant, claim):
    # 85% of charges, with UC capped at 12 times £1,071.09 for one child.
    year = 2026
    people = {}
    for name, age, cost in [
        ("a", 30, 0),
        ("b", 30, 0),
        ("own", 6, own),
        ("foster", 3, foster),
    ]:
        parent = age == 30
        facts = dict(
            age=age,
            is_parent=parent,
            is_claimant_or_partner=parent,
            is_benunit_head=name == "b",
            is_looked_after_by_local_authority=name == "foster",
            childcare_expenses=cost,
        )
        if parent:
            facts.update(
                employment_income=3_600,
                current_education="TERTIARY",
                childcare_grant_full_time_student=True,
            )
        if dependent is not None:
            facts["is_dependent_child_for_student_support"] = name == "own" or (
                name == "foster" and dependent
            )
        people[name] = {key: {year: value} for key, value in facts.items()}
    if reverse:
        people = dict(reversed(people.items()))
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {
                "b": {
                    "members": list(people),
                    "would_claim_uc": {year: True},
                    "would_claim_uc_childcare": {year: claim},
                }
            },
            "households": {"h": {"members": list(people), "region": {year: region}}},
        }
    )
    assert sim.calculate("uc_childcare_element", year)[0] == pytest.approx(uc, abs=0.01)
    assert sim.calculate("childcare_grant", year).sum() == pytest.approx(
        grant, abs=0.01
    )
