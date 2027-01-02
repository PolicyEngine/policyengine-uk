"""SI 2006/223 regulations 16 and 18, with 52 weeks at SI 2006/965 rates."""

import pytest

from policyengine_uk.tests.test_child_benefit_foster_children import (
    FOSTER,
    NATIONS,
    simulate,
)

ADOPTION = {"is_placed_for_adoption": True}
CARER = {"age": 35, "is_parent": True}
PAYABLE = "is_child_benefit_payable_for_person"


def child(placement, status, age=3):
    facts = dict(placement, age=age, is_claimant_or_partner=False)
    if status is not None:
        facts["placement_public_funding_status"] = status
    return facts


@pytest.mark.parametrize("year,annual", [(2025, 1354.6000), (2026, 1406.6000)])
def test_placement_cost(year, annual):
    # £26.05 or £27.05 x 52. £0 public cost is UNFUNDED, even £0.01 is FUNDED.
    homes, expected = [], []
    for region in NATIONS:
        for placement in (FOSTER, ADOPTION, {}):
            for status in (None, "UNKNOWN", "FUNDED", "UNFUNDED"):
                placed = child(placement, status)
                homes.append((region, [[CARER, placed]]))
                excluded = (placement == FOSTER and status != "UNFUNDED") or (
                    placement == ADOPTION and status == "FUNDED"
                )
                expected.append(0.0000 if excluded else annual)
    result, _ = simulate(year, homes, ["child_benefit"])
    assert result["child_benefit"] == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("year", [2015, 2016, 2017, 2018, 2019, 2030])
def test_placement_ends_at_18(year):
    homes = []
    for placement in (FOSTER, ADOPTION):
        for age in (17, 18):
            student = dict(
                child(placement, "FUNDED", age),
                current_education="UPPER_SECONDARY",
                age_started_or_accepted_current_education_or_training=16,
            )
            homes.append(("WALES", [[CARER, student]]))
    result, _ = simulate(year, homes, [PAYABLE])
    assert result[PAYABLE][1::2].tolist() == [False, True, False, True]


def test_eldest_in_both_orders():
    older = child(FOSTER, "UNFUNDED", 10)
    younger = child(ADOPTION, "FUNDED")
    homes = [
        ("LONDON", [[CARER, older, younger]]),
        ("SCOTLAND", [[CARER, younger, older]]),
        ("WALES", [[CARER, older, child(ADOPTION, "UNFUNDED")]]),
    ]
    result, _ = simulate(
        2025,
        homes,
        ["child_benefit_child_index", "child_benefit", "is_looked_after_child"],
    )
    ranks = result["child_benefit_child_index"].reshape(3, 3)
    assert ranks.tolist() == [[-1, 1, -1], [-1, -1, 1], [-1, 1, 2]]
    assert result["is_looked_after_child"].tolist() == [0, 1, 0, 0, 0, 1, 0, 1, 0]
    # Two payable children bring (£26.05 + £17.25) x 52.
    assert result["child_benefit"] == pytest.approx(
        [1354.6000, 1354.6000, 2251.6000], abs=0.001
    )


def test_charge_on_unfunded_foster_placement():
    # At £70,000 in 2026 the charge is half of £1,406.
    carer = dict(CARER, employment_income=70_000)
    homes = [
        ("WALES", [[carer, child(FOSTER, status)]]) for status in ("FUNDED", "UNFUNDED")
    ]
    result, _ = simulate(2026, homes, ["CB_HITC"])
    assert result["CB_HITC"].tolist() == [0, 0, 703, 0]


def test_cap_total_and_income():
    homes = [
        ("LONDON", [[CARER, child(FOSTER, status)]])
        for status in ("FUNDED", "UNFUNDED")
    ]
    variables = ["benefit_cap_welfare_benefits", "household_net_income"]
    result, _ = simulate(
        2025, homes, variables + ["universal_credit", "housing_benefit"]
    )
    for name in variables:
        funded, unfunded = result[name]
        assert unfunded - funded == pytest.approx(1354.6000, abs=0.001)
    for name in ("universal_credit", "housing_benefit"):
        assert result[name][0] == result[name][1]


def test_guardians_allowance_needs_separate_entitlement():
    # Section 77 entitlement and child-weeks are supplied for the last
    # carer only. The 2025 full rate is £22.10 x 52.
    holder = dict(
        CARER,
        is_entitled_to_guardians_allowance=True,
        guardians_allowance_full_rate_child_weeks=52,
    )
    homes = [
        ("WALES", [[CARER, child(FOSTER, "FUNDED")]]),
        ("WALES", [[CARER, child(FOSTER, "UNFUNDED")]]),
        ("WALES", [[holder, child(FOSTER, "UNFUNDED")]]),
    ]
    result, _ = simulate(2025, homes, [PAYABLE, "guardians_allowance"])
    assert result[PAYABLE][1::2].tolist() == [False, True, True]
    assert result["guardians_allowance"][::2] == pytest.approx(
        [0.0000, 0.0000, 1149.2000], abs=0.001
    )
