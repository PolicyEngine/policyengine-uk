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
