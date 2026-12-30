"""The benefit cap's start in Northern Ireland, and the limits before
7 November 2016.

Northern Ireland: SR 2016/55 reg. 1 (31 May 2016, £350 and £500 a week), SR
2016/375 (7 November 2016, £13,400 and £20,000 a year). Great Britain: HB Regs
2006 reg. 75G from 15 April 2013 (£350 and £500 a week, London included), then
reg. 75CA.

By hand for a lone parent of five in 2015-16 and 2016-17, out of work, with
council rent of 9,000:

- Income Support 73.10 x 52 = 3,801.20
- Child Tax Credit 547.50 + 5 x 2,781.30 = 14,454 in 2016-17. In 2015-16, with
  366 days, 545.34 + 5 x 2,781.60 = 14,453.34
- Child Benefit (20.70 + 4 x 13.70) x 52 = 3,926
- Housing Benefit 9,000, so 31,181.20 in all, and 31,180.54 in 2015-16
- 500 x 52 = 26,000: excess 5,181.20, and 5,180.54 in 2015-16
- 2016-17 in Northern Ireland: 5,181.20 x 310 / 365 = 4,400.47
- 20,000: excess 11,181.20, limited to 9,000 - 26 = 8,974
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

REGIONS = ["NORTHERN_IRELAND", "LONDON", "WALES", "SCOTLAND", "NORTH_EAST"]
FAMILY = dict(
    adults=[35], children=[3, 4, 5, 6, 7], rent=9_000, income_support=3_801.20
)


def situation(year, units):
    """Made-up families, each in a council home of its own."""
    people, benunits, households = {}, {}, {}
    for i, unit in enumerate(units):
        members = [f"a{i}_{j}" for j in range(len(unit["adults"]))]
        for name, age in zip(members, unit["adults"]):
            people[name] = {"age": {year: age}}
        people[members[0]].update(
            {
                "income_support_reported": {year: unit.get("income_support", 0)},
                "child_tax_credit_reported": {year: 1},
                "housing_benefit_reported": {year: 1},
                "employment_income": {year: unit.get("earnings", 0)},
            }
        )
        for j, age in enumerate(unit["children"]):
            people[f"c{i}_{j}"] = {"age": {year: age}}
            members.append(f"c{i}_{j}")
        benunits[f"b{i}"] = {"members": members, "would_claim_uc": {year: False}}
        households[f"h{i}"] = {
            "members": members,
            "region": {year: unit["region"]},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "rent": {year: unit["rent"]},
        }
    return {"people": people, "benunits": benunits, "households": households}


@pytest.mark.parametrize(
    "year,northern_ireland,great_britain",
    [
        (2015, 0, 5_180.54),
        (2016, 5_181.20 * 310 / 365, 5_181.20),
        # Both cut to 26 a year of Housing Benefit, London over 23,000 too:
        # 31,181.20 - 23,000 = 8,181.20.
        (2017, 8_974, 8_974),
    ],
)
def test_lone_parent_of_five(year, northern_ireland, great_britain):
    units = [dict(FAMILY, region=region) for region in REGIONS]
    simulation = Simulation(situation=situation(year, units))
    london = 8_181.20 if year == 2017 else great_britain
    expected = np.array(
        [northern_ireland, london, great_britain, great_britain, great_britain]
    )
    np.testing.assert_allclose(
        simulation.calculate("benefit_cap_welfare_benefits", year),
        31_180.54 if year == 2015 else 31_181.20,
        atol=0.01,
    )
    np.testing.assert_allclose(
        simulation.calculate("benefit_cap_reduction", year), expected, atol=0.01
    )
    np.testing.assert_allclose(
        simulation.calculate("housing_benefit", year), 9_000 - expected, atol=0.01
    )


def test_limits_and_share_in_every_year():
    system = Simulation(
        situation=situation(2025, [dict(FAMILY, region="WALES")])
    ).tax_benefit_system
    for year in range(2015, 2031):
        dwp = system.parameters(f"{year}-01-01").gov.dwp
        cap = dwp.benefit_cap
        limits = [
            cap.single.in_london,
            cap.single.outside_london,
            cap.non_single.in_london,
            cap.non_single.outside_london,
        ]
        if year <= 2016:
            assert limits == [18_200, 18_200, 26_000, 26_000]
        elif year <= 2022:
            assert limits == [15_410, 13_400, 23_000, 20_000]
        else:
            assert limits == [16_967, 14_753, 25_323, 22_020]
        assert dwp.benefit_cap_in_operation_in_northern_ireland == pytest.approx(
            {2015: 0, 2016: 310 / 365}.get(year, 1)
        )


def test_universal_credit_cap_follows_the_same_start():
    """A reform or a supplied award before the start meets no cap."""
    inputs = situation(2015, [dict(FAMILY, region=r) for r in REGIONS[:3]])
    for benunit in inputs["benunits"].values():
        benunit["universal_credit_pre_benefit_cap"] = {2015: 40_000}
    simulation = Simulation(situation=inputs)
    reduction = simulation.calculate("uc_benefit_cap_reduction", 2015)
    assert reduction[0] == 0
    assert (reduction[1:] > 0).all()


def test_part_year_takes_a_share_of_a_small_award():
    """The cap takes the whole of a 3,000 award for 310 of 365 days. Universal
    Credit is opened in Northern Ireland by a reform: claims began in 2017."""
    inputs = situation(2016, [dict(FAMILY, region="NORTHERN_IRELAND")])
    inputs["benunits"]["b0"].update(
        would_claim_uc={2016: True},
        universal_credit_pre_benefit_cap={2016: 3_000},
        uc_benefit_cap_welfare_benefits={2016: 36_000},
    )
    reform = Reform.from_dict(
        {"gov.dwp.universal_credit.in_operation_in_northern_ireland": {"2016": True}},
        country_id="uk",
    )
    simulation = Simulation(situation=inputs, reform=reform)
    assert simulation.calculate("uc_benefit_cap_reduction_after_floor", 2016)[
        0
    ] == pytest.approx(3_000 * 310 / 365, abs=0.01)


def test_reform_can_start_the_cap_earlier():
    reform = Reform.from_dict(
        {"gov.dwp.benefit_cap_in_operation_in_northern_ireland": {"2015": 1}},
        country_id="uk",
    )
    units = [dict(FAMILY, region="NORTHERN_IRELAND")]
    simulation = Simulation(situation=situation(2015, units), reform=reform)
    assert simulation.calculate("benefit_cap_reduction", 2015)[0] == pytest.approx(
        5_180.54, abs=0.01
    )


UNITS = st.fixed_dictionaries(
    {
        "adults": st.lists(st.integers(18, 80), min_size=1, max_size=2),
        "children": st.lists(st.integers(0, 15), max_size=6),
        "rent": st.sampled_from([0, 26, 27, 5_000, 9_000, 20_000]),
        "income_support": st.sampled_from([0, 3_801.20, 6_000]),
        "earnings": st.sampled_from([-1_000, 0, 5_000, 30_000]),
    }
)


@settings(
    max_examples=12,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    units=st.lists(UNITS, min_size=8, max_size=16),
    year=st.sampled_from([2015, 2016, 2017, 2023, 2027]),
)
def test_northern_ireland_is_great_britain_times_the_share(units, year):
    """The two nations' Housing Benefit caps differ only by the share of the
    year, and in 2015-16 Northern Ireland has none. FAMILY is always drawn, so
    the cap binds in every example."""
    units = [FAMILY, *units]
    drawn = [dict(u, region=r) for r in ("NORTHERN_IRELAND", "WALES") for u in units]
    simulation = Simulation(situation=situation(year, drawn))
    reduction = simulation.calculate("housing_benefit_benefit_cap_reduction", year)
    northern_ireland, wales = np.split(np.asarray(reduction), 2)
    share = {2015: 0, 2016: 310 / 365}.get(year, 1)
    np.testing.assert_allclose(northern_ireland, wales * share, atol=0.02)
    # The reduction is never more than the excess over the limit or the award.
    welfare = np.split(simulation.calculate("benefit_cap_welfare_benefits", year), 2)[1]
    award = np.split(simulation.calculate("housing_benefit_pre_benefit_cap", year), 2)[
        1
    ]
    assert (wales <= np.maximum(award - 26, 0) + 0.01).all()
    limit = {2015: 18_200, 2016: 18_200}.get(year, 13_400)
    assert (wales <= np.maximum(welfare - limit, 0) + 0.01).all()
