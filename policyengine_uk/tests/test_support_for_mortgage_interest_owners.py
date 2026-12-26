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


def test_joint_tenant_of_only_one_owner():
    first = ("first", 75, 100_000, {}, {"share_of_household_rent": 0.5})
    worker = (
        "worker",
        35,
        0,
        {"employment_income": 40_000, "weekly_hours": 35},
        {"share_of_household_rent": 0.5},
    )
    # Only the second owner bears £131.45 per week.
    assert loans([first, PC, worker], [["first", "pc", "worker"]]) == pytest.approx(
        [3660, 7320 - 52 * 131.45, 0], abs=0.001
    )


@pytest.mark.parametrize("support", [False, True])
def test_under_25_esa(support):
    owner = ("owner", 75, 100_000, {}, {})
    son = (
        "son",
        23,
        0,
        {"esa_income_reported": 3700, "esa_includes_support_component": support},
        {"claimant_or_partner_esa_income": 3700, "esa_income": 3700},
    )
    assert loans([owner, son], [["owner", "son"]], 2025) == pytest.approx(
        [3660 - (52 * 19.65 if support else 0), 0], abs=0.001
    )


@pytest.mark.parametrize("away", [False, True])
def test_operations_do_not_exempt_a_normally_resident_son(away):
    son = (
        "son",
        35,
        0,
        {
            "employment_income": 40_000,
            "weekly_hours": 40,
            "is_away_on_armed_forces_operations": away,
        },
        {},
    )
    assert loans([PC, son], [["pc", "son"]]) == pytest.approx(
        [7320 - 52 * 131.45, 0], abs=0.001
    )


@pytest.mark.parametrize(
    "award",
    [
        "income_support",
        "claimant_or_partner_jsa_income",
        "claimant_or_partner_esa_income",
    ],
)
@pytest.mark.parametrize("operations", [True, False], ids=["operations", "assessment"])
def test_legacy_owner_exemptions(award, operations):
    owner = ("owner", 50, 200_000, {}, {award: 4000})
    if operations:
        son = (
            "son",
            30,
            0,
            {
                "employment_income": 40_000,
                "weekly_hours": 40,
                "is_away_on_armed_forces_operations": True,
            },
            {},
        )
    else:
        son = (
            "son",
            22,
            0,
            {"esa_income_reported": 3700, "esa_includes_support_component": False},
            {"claimant_or_partner_esa_income": 3700, "esa_income": 3700},
        )
    # IS Sch 3 para 18(7), JSA Sch 2 para 17(7), ESA Sch 6 para 19(7).
    # £200,000 × 3.66%, less 52 × £126.65 only for the worker.
    expected = 734.20 if operations else 7320
    assert loans([owner, son], [["owner", "son"]], 2025) == pytest.approx(
        [expected, 0], abs=0.001
    )


def test_adult_son_with_own_share_of_debt_is_a_co_owner():
    mother = ("mother", 55, 200_000, {}, {"income_support": 4000})
    son = ("son", 30, 100_000, {"employment_income": 40_000, "weekly_hours": 40}, {})
    # No £131.45 weekly deduction from the mother's loan.
    assert loans([mother, son], [["mother", "son"]]) == [7320, 0]
