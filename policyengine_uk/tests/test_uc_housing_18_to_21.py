"""SI 2017/252 and SI 2018/1129, using a council tenancy with no income."""

import pytest

from policyengine_uk import Simulation


def _claim(
    year=2017, age=19, *, excluded=True, partner=None, child=False, region="LONDON"
):
    people = {"renter": {"age": {year: age}}}
    if partner is not None:
        people["partner"] = {"age": {year: partner}}
    if child:
        people["child"] = {"age": {year: 2}}
    for name, person in people.items():
        person["is_claimant_or_partner"] = {year: name != "child"}
    family = {"members": list(people), "would_claim_uc": {year: True}}
    if excluded is not None:
        family["uc_young_adult_housing_costs_excluded"] = {year: excluded}
    return Simulation(
        situation={
            "people": people,
            "benunits": {"family": family},
            "households": {
                "home": {
                    "members": list(people),
                    "region": {year: region},
                    "tenure_type": {year: "RENT_FROM_COUNCIL"},
                    "rent": {year: 5_000},
                }
            },
        }
    )


def test_exclusion_guidance_covers_partial_years():
    variable = _claim().tax_benefit_system.variables[
        "uc_young_adult_housing_costs_excluded"
    ]
    assert "every assessment period" in variable.documentation
    assert "Leave unset" in variable.documentation


@pytest.mark.parametrize("year", range(2015, 2021))
def test_without_entry_keeps_full_rent(year):
    sim = _claim(year, excluded=None)
    sim.set_input("rent", year, [6_504])
    assert sim.calculate("uc_housing_costs_element", year)[0] == 6_504
    explicit = _claim(year, excluded=False)
    explicit.set_input("rent", year, [6_504])
    # Main passes through the full council rent for this lone tenant.
    # Supply it independently of the exclusion formula for the award comparison.
    explicit.set_input("uc_housing_costs_element", year, [6_504])
    for variable in ("uc_maximum_amount", "universal_credit"):
        assert sim.calculate(variable, year)[0] == explicit.calculate(variable, year)[0]


@pytest.mark.parametrize(
    "year,age,earnings",
    [
        (2017, 21, 0),  # Turns 22 after the first assessment period.
        (2017, 19, 11 * 420),  # Earnings exception after the first month.
        (2018, 19, 0),  # Six months protected by previous earnings.
    ],
)
def test_partial_year_leave_unset(year, age, earnings):
    sim = _claim(year, age, excluded=None)
    sim.set_input("rent", year, [5_400])
    sim.set_input("employment_income", year, [earnings])
    assert sim.calculate("uc_housing_costs_element", year)[0] == 5_400


def test_full_year_excluded():
    sim = _claim(2017, age=21)
    sim.set_input("rent", 2017, [5_400])
    assert sim.calculate("uc_housing_costs_element", 2017)[0] == 0


def test_first_five_days_of_exclusion():
    sim = _claim(2016)
    sim.set_input("rent", 2016, [6_504])
    # SI 2017/252 commenced on 1 April, five days before the tax year ended.
    assert (
        round(float(sim.calculate("uc_housing_costs_element", 2016)[0]), 2) == 6_414.90
    )


def test_single_19_year_old_2017():
    sim = _claim()
    assert sim.calculate("universal_credit", 2017)[0] == pytest.approx(
        251.77 * 12, abs=0.01
    )
    assert sim.calculate("uc_housing_costs_element", 2017)[0] == 0


@pytest.mark.parametrize(
    "year,options,days_paid",
    [
        (2017, {"excluded": None}, 365),
        (2017, {"excluded": False}, 365),
        (2017, {"age": 17}, 365),
        (2017, {"age": 18}, 0),
        (2017, {"age": 21}, 0),
        (2017, {"age": 22}, 365),
        (2017, {"partner": 20}, 365),
        (2017, {"partner": 17}, 0),  # Ineligible partner, single claim.
        (2017, {"child": True}, 365),
        (2016, {}, 360),  # Excluded 1 to 5 April.
        (2017, {"region": "NORTHERN_IRELAND"}, 174),  # Paid to 26 September.
        (2018, {}, 96),  # 31 December to 5 April inclusive.
        (2019, {}, 366),
    ],
)
def test_housing_costs(year, options, days_paid):
    sim = _claim(year, **options)
    days_in_year = 366 if year == 2019 else 365
    assert sim.calculate("uc_housing_costs_element", year)[0] == pytest.approx(
        5_000 * days_paid / days_in_year, abs=0.01
    )


@pytest.mark.parametrize(
    "pay,rent,renew,expected_housing,expected_uc",
    [
        # £5.90 × 16 × 52 / 12 rounds down to £409 a month (UC reg 6).
        (4_908, 7_200, False, 7_200, 7_129.20),
        (12_000, 7_300, False, 7_300, 3_050.49),
        # £408 a month, with the exclusion assessed again until repeal.
        (4_896, 7_300, True, 1_920, 251.77 * 12 + 1_920 - 0.63 * 4_896),
    ],
)
def test_exclusion_needs_a_new_assessment_each_year(
    pay, rent, renew, expected_housing, expected_uc
):
    sim = _claim()
    sim.set_input("rent", 2017, [rent])
    sim.set_input("employment_income", 2017, [0])
    sim.set_input("age", 2018, [20])
    sim.set_input("employment_income", 2018, [pay])
    sim.set_input("rent", 2018, [rent])
    sim.set_input("is_claimant_or_partner", 2018, [True])
    sim.set_input("would_claim_uc", 2018, [True])
    sim.set_input("region", 2018, ["LONDON"])
    sim.set_input("tenure_type", 2018, ["RENT_FROM_COUNCIL"])
    if renew:
        sim.set_input("uc_young_adult_housing_costs_excluded", 2018, [True])
    assert sim.calculate("uc_housing_costs_element", 2017)[0] == pytest.approx(
        0, abs=0.01
    )
    assert [
        sim.calculate(name, 2018)[0]
        for name in ("uc_housing_costs_element", "universal_credit")
    ] == pytest.approx([expected_housing, expected_uc], abs=0.01)


def test_exclusion_is_specific_to_the_benefit_unit():
    sim = Simulation(
        situation={
            "people": {p: {"age": {2017: 19}} for p in ("a", "b")},
            "benunits": {
                "first": {
                    "members": ["a"],
                    "uc_young_adult_housing_costs_excluded": {2017: True},
                },
                "second": {"members": ["b"]},
            },
            "households": {
                p: {
                    "members": [p],
                    "region": {2017: "LONDON"},
                    "tenure_type": {2017: "RENT_FROM_COUNCIL"},
                    "rent": {2017: 5_000},
                }
                for p in ("a", "b")
            },
        }
    )
    assert sim.calculate("uc_housing_costs_element", 2017) == pytest.approx(
        [0, 5_000], abs=0.01
    )


def test_one_entry_covering_two_tax_years():
    sim = _claim(excluded=None)
    name = "uc_young_adult_housing_costs_excluded"
    sim.set_input(name, "year:2017:2", [True])
    assert [sim.calculate(name, year)[0] for year in (2017, 2018, 2019)] == [
        True,
        True,
        False,
    ]
