"""Family-level role selection for the joint Child Benefit charge."""

import pytest

from policyengine_uk.tests.test_structural_reform_periods import (
    HOUSEHOLD_HICBC,
    construct,
    couple,
    money,
    side_by_side,
)


def test_joint_charge_ranks_non_dependants_across_age_gap():
    families = {}
    for age, partner in ((46, 27), (47, 27), (50, 27), (34, 19), (35, 19)):
        for pay in ((30_000, 70_000), (45_000, 45_000)):
            family = couple(pay, child=True, years=(2026,))
            for name, years in (("person1", age), ("person2", partner)):
                person = family["people"][name]
                person["age"] = {2026: years}
                person["date_of_birth"] = {2026: (2026 - years) * 10_000 + 1006}
            families[f"gap{age}_{pay[0]}"] = family
    sim = construct(side_by_side(**families), {HOUSEHOLD_HICBC: {"2026": True}})
    # Both incomes together exceed £80,000. Floor £27.05 x 52.
    assert money(sim, "CB_HITC", 2026) == pytest.approx(
        [0, 1406, 0, 1406, 0, 0] * 5, abs=0.01
    )


@pytest.mark.parametrize("filled", [False, True])
def test_joint_charge_preserves_unmarked_family_after_false_fill(filled):
    families = side_by_side(
        marked=couple((45_000, 45_000), child=True),
        blank=couple((45_000, 45_000), child=True),
        excluded=couple((45_000, 45_000), child=True),
        parent=couple((45_000, 45_000), child=True),
    )
    for name, person in families["people"].items():
        if name.startswith("parent"):
            if name == "parent_person1":
                person["age"] = {2025: 65}
                person["date_of_birth"] = {2025: 19601006}
                person["is_parent"] = {2025: True}
            if not filled:
                continue
        if name.startswith("blank") and not filled:
            continue
        # Reloading fills missing flags with False.
        person["is_claimant_or_partner"] = {
            2025: name in ("marked_person1", "marked_person2", "excluded_person1")
        }
    sim = construct(families, {HOUSEHOLD_HICBC: {"2025": True}})
    # Floor £26.05 x 52. A sole marked claimant is below the threshold.
    totals = money(sim, "CB_HITC", 2025).reshape(4, 3).sum(axis=1)
    assert totals == pytest.approx([1354, 1354, 0, 1354], abs=0.01)
