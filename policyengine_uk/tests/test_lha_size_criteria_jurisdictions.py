"""Test that Local Housing Allowance reforms follow the rental market area."""

import pytest

from policyengine_uk import Simulation

YEAR = 2026
AREAS = {
    "MAIDSTONE": "SOUTH_EAST",
    "LOTHIAN": "SCOTLAND",
    "CARDIFF": "WALES",
    "BELFAST": None,
}

CASES = [
    pytest.param(
        35,
        {},
        {},
        "shared_accommodation_age_threshold",
        36,
        ("B", "B"),
        ("A", "A"),
        id="A higher age threshold moves both shared rates",
    ),
    pytest.param(
        30,
        {"pip_dl": 1},
        {},
        "shared_accommodation_exception_benefits",
        ["uc_receives_attendance_allowance", "dla_sc_middle_plus"],
        ("B", "B"),
        ("B", "A"),
        id="Removing an exception moves the Universal Credit shared rate",
    ),
    pytest.param(
        40,
        {"pip_dl": 1, "has_non_resident_overnight_carer": True},
        {},
        "overnight_care_benefits",
        [
            "attendance_allowance",
            "armed_forces_independence_payment",
            "dla_sc_middle_plus",
        ],
        ("C", "C"),
        ("B", "B"),
        id="Removing a benefit moves working-age overnight care rooms",
    ),
    pytest.param(
        75,
        {"attendance_allowance": 1, "has_non_resident_overnight_carer": True},
        {},
        "overnight_care_benefits",
        ["armed_forces_independence_payment", "dla_sc_middle_plus", "pip_dl"],
        ("C", "C"),
        ("B", "B"),
        id="Removing a benefit moves pension-age overnight care rooms",
    ),
    pytest.param(
        40,
        {},
        {"age": 8, "dla_sc_middle_plus": 1, "has_non_resident_overnight_carer": True},
        "overnight_care_beyond_claimant",
        False,
        ("D", "D"),
        ("C", "C"),
        id="Limiting overnight care to the claimant moves a child's room",
    ),
]


def situation(age, adult_inputs, child_inputs):
    """Build private renters in all four nations, with Belfast supplied by area."""
    people, benunits, households = {}, {}, {}
    for area, region in AREAS.items():
        adult = f"{area} adult"
        members = [adult]
        people[adult] = {
            key: {YEAR: value}
            for key, value in {
                "age": age,
                "housing_benefit_reported": 1,
                **adult_inputs,
            }.items()
        }
        if child_inputs:
            child = f"{area} child"
            people[child] = {key: {YEAR: value} for key, value in child_inputs.items()}
            members.append(child)
        benunits[area] = {
            "members": members,
            "would_claim_housing_benefit": {YEAR: True},
            "claims_universal_credit": {YEAR: False},
            "housing_benefit_applicable_income": {YEAR: 0},
            "housing_benefit_benefit_cap_reduction": {YEAR: 0},
        }
        households[area] = {
            "members": members,
            "brma": {YEAR: area},
            "rent": {YEAR: 30_000},
            "tenure_type": {YEAR: "RENT_PRIVATELY"},
        }
        if region is not None:
            households[area]["region"] = {YEAR: region}
    return {"people": people, "benunits": benunits, "households": households}


@pytest.mark.parametrize(
    "agency", ["dwp", "dfc"], ids=["Reform Great Britain", "Reform Northern Ireland"]
)
@pytest.mark.parametrize("age,adult,child,leaf,value,standard,reformed", CASES)
def test_lha_size_criteria_follow_the_rental_market_area(
    agency, age, adult, child, leaf, value, standard, reformed
):
    household_inputs = situation(age, adult, child)
    reform = {f"gov.{agency}.LHA.{leaf}": {str(YEAR): value}}
    baseline = Simulation(situation=household_inputs)
    simulation = Simulation(situation=household_inputs, reform=reform)

    target = [
        reformed if (area == "BELFAST") == (agency == "dfc") else standard
        for area in AREAS
    ]
    for index, (category, award, rate, factor) in enumerate(
        (
            (
                "housing_benefit_LHA_category",
                "housing_benefit",
                "housing_benefit_LHA_rate",
                52,
            ),
            ("LHA_category", "uc_housing_costs_element", "uc_LHA_cap", 12),
        )
    ):
        assert baseline.calculate(category, YEAR).tolist() == [standard[index]] * len(
            AREAS
        )
        assert simulation.calculate(category, YEAR).tolist() == [
            categories[index] for categories in target
        ]
        before = baseline.calculate(award, YEAR) / factor
        after = simulation.calculate(award, YEAR) / factor
        assert before == pytest.approx(baseline.calculate(rate, YEAR) / factor)
        assert after == pytest.approx(simulation.calculate(rate, YEAR) / factor)
        for i, categories in enumerate(target):
            assert bool(after[i] < before[i]) == (categories[index] != standard[index])
