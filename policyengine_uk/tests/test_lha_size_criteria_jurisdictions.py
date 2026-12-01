"""Test that Local Housing Allowance reforms follow the rental market area."""

from pathlib import Path

import pytest
from policyengine_core.parameters import ParameterNode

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
        id="Removing Attendance Allowance moves pension-age HB and calculated UC housing costs",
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


def renter_situations(
    areas, age, adult_inputs, child_inputs, year, dwelling_inputs=None
):
    """Build private renters, with Northern Ireland households specified by BRMA."""
    dwelling_inputs = dwelling_inputs or {}
    people, benunits, households = {}, {}, {}
    for area, region in areas.items():
        adult = f"{area} adult"
        members = [adult]
        people[adult] = {
            key: {year: value}
            for key, value in {
                "age": age,
                "housing_benefit_reported": 1,
                **adult_inputs,
            }.items()
        }
        if child_inputs:
            child = f"{area} child"
            people[child] = {key: {year: value} for key, value in child_inputs.items()}
            members.append(child)
        benunits[area] = {
            "members": members,
            "would_claim_housing_benefit": {year: True},
            "claims_universal_credit": {year: False},
            "housing_benefit_applicable_income": {year: 0},
            "housing_benefit_benefit_cap_reduction": {year: 0},
        }
        households[area] = {
            "members": members,
            "brma": {year: area},
            "rent": {year: 30_000},
            "tenure_type": {year: "RENT_PRIVATELY"},
            **{key: {year: value} for key, value in dwelling_inputs.items()},
        }
        if region is not None:
            households[area]["region"] = {year: region}
    return {"people": people, "benunits": benunits, "households": households}


@pytest.mark.parametrize(
    "agency", ["dwp", "dfc"], ids=["Reform Great Britain", "Reform Northern Ireland"]
)
@pytest.mark.parametrize("age,adult,child,leaf,value,standard,reformed", CASES)
def test_lha_size_criteria_follow_the_rental_market_area(
    agency, age, adult, child, leaf, value, standard, reformed
):
    household_inputs = renter_situations(AREAS, age, adult, child, YEAR)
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


def private_renter(area, age, year=YEAR, *, person_inputs=None, dwelling_inputs=None):
    """Build one HB claimant and calculate the UC housing component in isolation."""
    return renter_situations(
        {area: AREAS.get(area)},
        age,
        person_inputs or {},
        {},
        year,
        dwelling_inputs,
    )


@pytest.mark.parametrize(
    "area,agency,weekly_rate",
    [("BELFAST", "dfc", 139.34), ("MAIDSTONE", "dwp", None)],
)
def test_pension_age_hb_uses_the_self_contained_category(area, agency, weekly_rate):
    inputs = private_renter(
        area, 75, dwelling_inputs={"is_shared_accommodation": False}
    )
    simulation = Simulation(
        situation=inputs,
        reform={f"gov.{agency}.LHA.shared_accommodation_age_threshold": {"2026": 76}},
    )
    assert simulation.calculate("housing_benefit_pension_age_regulations_apply", YEAR)[
        0
    ]
    assert simulation.calculate("housing_benefit_LHA_category", YEAR).tolist() == ["B"]
    if weekly_rate is not None:
        assert simulation.calculate("housing_benefit", YEAR)[0] / 52 == pytest.approx(
            weekly_rate, abs=0.005
        )


@pytest.mark.parametrize(
    "age,bedrooms,person_inputs,hb_category,hb_week,uc_category,uc_month",
    [
        pytest.param(40, 1, {"pip_dl": 1}, "B", 139.34, "C", 676.86, id="living room"),
        pytest.param(
            40,
            2,
            {"housing_benefit_overnight_care_evidence_accepted": True},
            "C",
            155.77,
            "B",
            605.47,
            id="accepted evidence",
        ),
        pytest.param(75, 1, {"pip_dl": 1}, "B", 139.34, "C", 676.86, id="pension age"),
        pytest.param(
            75,
            2,
            {"pip_dl": 1},
            "C",
            155.77,
            "C",
            676.86,
            id="pension age with a bedroom",
        ),
        pytest.param(
            40,
            2,
            {"pip_dl": 1, "housing_benefit_overnight_carer_has_bedroom": False},
            "B",
            139.34,
            "C",
            676.86,
            id="spare bedroom unavailable to the carer",
        ),
        pytest.param(
            30, 1, {"pip_dl": 1}, "A", 75.75, "C", 676.86, id="young individual"
        ),
    ],
)
def test_hb_and_uc_have_distinct_overnight_care_conditions(
    age, bedrooms, person_inputs, hb_category, hb_week, uc_category, uc_month
):
    inputs = private_renter(
        "BELFAST",
        age,
        person_inputs={"has_non_resident_overnight_carer": True, **person_inputs},
        dwelling_inputs={"num_bedrooms": bedrooms},
    )
    # Isolate the overnight-care exception from the severe disability premium.
    inputs["benunits"]["BELFAST"][
        "housing_benefit_severe_disability_premium_applies"
    ] = {YEAR: False}
    simulation = Simulation(situation=inputs)
    assert simulation.calculate("housing_benefit_LHA_category", YEAR).tolist() == [
        hb_category
    ]
    assert simulation.calculate("housing_benefit", YEAR)[0] / 52 == pytest.approx(
        hb_week, abs=0.005
    )
    assert simulation.calculate("LHA_category", YEAR).tolist() == [uc_category]
    assert simulation.calculate("uc_housing_costs_element", YEAR)[
        0
    ] / 12 == pytest.approx(uc_month, abs=0.005)


@pytest.fixture(scope="module")
def ni_lha_parameters():
    path = Path(__file__).resolve().parents[1] / "parameters" / "gov" / "dfc" / "LHA"
    return ParameterNode("gov.dfc.LHA", directory_path=str(path))


@pytest.mark.parametrize(
    "date,afip,pip",
    [
        ("2013-12-23", False, False),
        ("2013-12-24", True, False),
        ("2016-04-30", True, False),
        ("2016-06-20", True, True),
    ],
)
def test_ni_overnight_care_benefits_follow_commencement(
    ni_lha_parameters, date, afip, pip
):
    expected = {"attendance_allowance", "dla_sc_middle_plus"}
    if afip:
        expected.add("armed_forces_independence_payment")
    if pip:
        expected.add("pip_dl")
    assert set(ni_lha_parameters.overnight_care_benefits(date)) == expected


@pytest.mark.parametrize("year,category", [(2015, "B"), (2016, "B"), (2017, "C")])
def test_ni_hb_uses_the_april_overnight_care_benefits(year, category):
    simulation = Simulation(
        situation=private_renter(
            "BELFAST",
            40,
            year,
            person_inputs={"pip_dl": 1, "has_non_resident_overnight_carer": True},
            dwelling_inputs={"num_bedrooms": 2},
        )
    )
    assert simulation.calculate("housing_benefit_LHA_category", year).tolist() == [
        category
    ]


def test_ni_hb_shared_age_increases_in_january_2012(ni_lha_parameters):
    age_threshold = ni_lha_parameters.shared_accommodation_age_threshold
    assert age_threshold("2011-12-31") == 25
    assert age_threshold("2012-01-01") == 35


def test_ni_uc_disability_exceptions_start_at_rollout(ni_lha_parameters):
    exceptions = ni_lha_parameters.shared_accommodation_exception_benefits
    assert exceptions("2017-09-26") == []
    assert set(exceptions("2017-09-27")) == {
        "uc_receives_attendance_allowance",
        "dla_sc_middle_plus",
        "pip_dl",
    }


@pytest.mark.parametrize(
    "area,year,specified",
    [("MAIDSTONE", 2017, False), ("BELFAST", 2017, True), ("BELFAST", 2018, False)],
)
def test_uc_shared_rate_disability_exception_uses_local_april_rules(
    area, year, specified
):
    inputs = private_renter(area, 30, year, person_inputs={"pip_dl": 1})
    simulation = Simulation(situation=inputs)
    assert simulation.calculate(
        "is_lha_shared_accommodation_rate_specified_renter", year
    ).tolist() == [specified]


@pytest.mark.parametrize(
    "agency,category,hb_week,uc_month",
    [
        (None, "B", 119.79, 520.52),
        ("dwp", "B", 119.79, 520.52),
        ("dfc", "A", 74.22, 322.50),
    ],
)
def test_north_ni_uses_its_own_shared_rate_threshold(
    agency, category, hb_week, uc_month
):
    inputs = private_renter("NORTH_NI", 35)
    reform = (
        {f"gov.{agency}.LHA.shared_accommodation_age_threshold": {"2026": 36}}
        if agency
        else None
    )
    simulation = Simulation(situation=inputs, reform=reform)
    assert simulation.calculate("housing_benefit_LHA_category", YEAR).tolist() == [
        category
    ]
    assert simulation.calculate("LHA_category", YEAR).tolist() == [category]
    assert simulation.calculate("housing_benefit", YEAR)[0] / 52 == pytest.approx(
        hb_week, abs=0.005
    )
    assert simulation.calculate("uc_housing_costs_element", YEAR)[
        0
    ] / 12 == pytest.approx(uc_month, abs=0.005)
