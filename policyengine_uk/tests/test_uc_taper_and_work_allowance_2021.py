"""Universal Credit's lower taper and higher work allowances from 24 November 2021.

SI 2021/1283 regs 1 to 3, and SR 2021/302 in Northern Ireland: for an
assessment period that ends on or after 24 November 2021 the taper is 55%, not
63%, and the monthly work allowances are 335 and 557, not 293 and 515. Of the
twelve periods that run from the 6th to the 5th and end in 2021-22, seven end
before that day and five on or after it. The first of the twelve began before 12
April 2021, so it has the rates of 2020-21: a work allowance of 292 or 512, and a
maximum amount of 1.62 less for a single person, 2.54 for a couple and 1.25 for
each child (SI 2021/162 arts 1(3)(p) and 33; SR 2021/82).

By hand for a lone parent whose net earnings are 1,200 a month, with a housing
costs element: 0.63 x (1,200 - 292) = 572.04, 0.63 x (1,200 - 293) = 571.41 and 0.55 x
(1,200 - 335) = 475.75, so 572.04 + 6 x 571.41 + 5 x 475.75 = 6,379.25 for the
year. With 63% all year it would be 6,856.92. The model counts the 2.87 that the first
month's maximum amount is lower as a reduction too.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
MEANS_TEST = "gov.dwp.universal_credit.means_test."
# Monthly (allowance with housing, without, taper) by year, reg. 22.
RULES = {
    2017: (192, 397, 0.63),
    2020: (292, 512, 0.63),
    2022: (344, 573, 0.55),
    2025: (411, 684, 0.55),
}


def april_rise(adults, children):
    """What a month's maximum amount gained on 12 April 2021."""
    return (2.54 if adults == 2 else 1.62) + 1.25 * children


def reduction(year, net, eligible, housing, maximum, rise):
    """The yearly reduction for net earnings of ``net`` a month, at most the
    maximum amount of each assessment period, on average ``maximum`` a month. In
    2021-22 the first six periods have £86.67 more (SI 2021/313 reg. 2), the
    first of them has a maximum amount ``rise`` lower, and each amount is in whole
    pence, half a penny up (reg. 6(1))."""

    def month(rules, maximum=maximum):
        lower, higher, taper = rules
        allowance = (lower if housing else higher) if eligible else 0
        return min(max(net - allowance, 0) * taper, maximum)

    if year == 2021:
        plain = round((maximum - 6 * 86.67 / 12) * 100)
        award = 0
        for periods, most, (lower, higher, percent) in [
            (1, plain + 8_667 - round(rise * 100), (292, 512, 63)),
            (5, plain + 8_667, (293, 515, 63)),
            (1, plain, (293, 515, 63)),
            (5, plain, (335, 557, 55)),
        ]:
            allowance = (lower if housing else higher) if eligible else 0
            above = max(round(net * 100) - allowance * 100, 0)
            award += periods * max(most - (above * percent + 50) // 100, 0)
        return max(maximum * 12 - award / 100, 0)
    return 12 * month(RULES[year])


def simulate(families, year, reform=None):
    """Each family is (net monthly earnings, adults, children, rent, region)."""
    people, benunits, households = {}, {}, {}
    for i, (net, adults, children, rent, region) in enumerate(families):
        members = [f"a{i}_{j}" for j in range(adults)]
        for name in members:
            people[name] = {"age": {year: 40}}
        for j in range(children):
            people[f"c{i}_{j}"] = {"age": {year: 6 + j}}
            members.append(f"c{i}_{j}")
        # A second family in the home, with no claim, changes nothing.
        people[f"o{i}"] = {"age": {year: 19}, "employment_income": {year: 9_000}}
        benunits[f"b{i}"] = {
            "members": members,
            "would_claim_uc": {year: True},
            "uc_earned_income_before_work_allowance": {year: net * 12},
        }
        benunits[f"o_unit{i}"] = {
            "members": [f"o{i}"],
            "would_claim_uc": {year: False},
        }
        households[f"h{i}"] = {
            "members": [*members, f"o{i}"],
            "region": {year: region},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "rent": {year: rent},
        }
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


def reductions(simulation, year):
    return simulation.calculate("uc_income_reduction", year)[::2]


def test_a_lone_parent_in_2021_22():
    families = [(1_200, 1, 1, 12_000, region) for region in REGIONS]
    simulation = simulate(families, 2021)
    np.testing.assert_allclose(
        reductions(simulation, 2021), 6_379.25 + april_rise(1, 1), atol=0.01
    )


@pytest.mark.parametrize("year", [2017, 2020, 2021, 2022, 2025])
@pytest.mark.parametrize("rent", [0, 30_000])
def test_around_each_allowance(year, rent):
    """Zero, each limit exactly, a penny over it, between and well above."""
    nets = [0, 293, 293.01, 314, 335, 335.01, 515, 515.01, 536, 557, 557.01, 900]
    families = [
        (net, adults, children, rent, "WALES")
        for net in nets
        for adults, children in [(1, 0), (1, 2), (2, 0), (2, 2)]
    ]
    simulation = simulate(families, year)
    maximum = simulation.calculate("uc_maximum_amount", year)[::2]
    expected = [
        reduction(
            year, net, children > 0, rent > 0, most / 12, april_rise(adults, children)
        )
        for (net, adults, children, _, _), most in zip(families, maximum)
    ]
    np.testing.assert_allclose(reductions(simulation, year), expected, atol=0.02)


@settings(
    max_examples=8,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    families=st.lists(
        st.tuples(
            st.integers(0, 300_000).map(lambda pence: pence / 100),
            st.integers(1, 2),
            st.integers(0, 3),
            st.sampled_from([0, 6_000, 20_000]),
            st.sampled_from(REGIONS),
        ),
        min_size=20,
        max_size=40,
    ),
    year=st.sampled_from([2020, 2021, 2021, 2022]),
)
def test_drawn_families(families, year):
    simulation = simulate(families, year)
    maximum = simulation.calculate("uc_maximum_amount", year)[::2]
    housing = simulation.calculate("uc_housing_costs_element", year)[::2] > 0
    expected = [
        reduction(
            year,
            net,
            children > 0,
            has_housing,
            most / 12,
            april_rise(adults, children),
        )
        for (net, adults, children, _, _), has_housing, most in zip(
            families, housing, maximum
        )
    ]
    np.testing.assert_allclose(reductions(simulation, year), expected, atol=0.02)


def test_an_award_that_starts_with_the_lower_taper():
    """A single person of 40 with net earnings of 580 a month. The first six
    periods have the uplift: 409.89 - 63% x 580 = 44.49 in the first and 411.51 -
    365.40 = 46.11 in the others. The seventh has a maximum of 324.84, less than
    365.40. The last five take off 55%, or 319, and pay 5.84. In all 44.49 + 5 x
    46.11 + 5 x 5.84 = 304.24."""
    simulation = simulate([(580, 1, 0, 0, region) for region in REGIONS], 2021)
    award = simulation.calculate("universal_credit", 2021)[::2]
    np.testing.assert_allclose(award, 304.24, atol=0.01)


def test_four_children_and_earnings_just_above_the_allowance():
    """Four children born before April 2017 and 518 a month. The maximum is 509.91
    + 282.50 + 3 x 237.08 = 1,503.65, the first month 7.54 less. 63% of 6 is 3.78
    in the first period and 63% of 3 is 1.89 in the next six; then nothing comes
    off. 1,496.11 + 86.67 - 3.78 + 5 x (1,590.32 - 1.89) + 1,503.65 - 1.89 + 5 x
    1,503.65 = 18,541.16."""
    award = simulate([(518, 2, 4, 0, "LONDON")], 2021).calculate(
        "universal_credit", 2021
    )
    assert award[0] == pytest.approx(18_541.16, abs=0.01)


@pytest.mark.parametrize(
    "claimants, child, home, expected",
    [
        ([{"age": 22}], None, {}, 1.28),
        ([{"age": 22}, {"age": 23}], None, {}, 2.01),
        ([{"age": 40}, {"age": 22}], None, {}, 2.54),
        ([{"age": 40, "uc_limited_capability_for_WRA": True}], None, {}, 1.62 + 1.71),
        (
            [{"age": 40}],
            {"age": 6, "is_disabled_for_benefits": True},
            {},
            1.62 + 1.25 + 0.64,
        ),
        (
            [{"age": 40}],
            {"age": 6, "dla_sc_category": "HIGHER"},
            {},
            1.62 + 1.25 + 2.12,
        ),
        (
            [
                {
                    "age": 40,
                    "uc_has_regular_and_substantial_caring_responsibilities": True,
                }
            ],
            None,
            {},
            # A home with a carer keeps one test for the year.
            0,
        ),
        # The home also holds a grown child of the claimant, with no claim, whose
        # contribution to the rent was 38p lower.
        (
            [{"age": 50}],
            None,
            {"tenure_type": "RENT_FROM_COUNCIL", "rent": 6_000},
            1.62 - 0.38,
        ),
    ],
)
@pytest.mark.parametrize("year", [2020, 2021, 2022])
def test_the_first_period_has_last_years_rates(claimants, child, home, expected, year):
    """SI 2021/162 Sch 13 and art 33(3) against SI 2020/234 Sch 13. Nobody here has
    an income, so nothing else comes off the maximum amount."""
    people = {
        f"adult{i}": {"is_claimant_or_partner": True, **a}
        for i, a in enumerate(claimants)
    }
    if child:
        people["child"] = child
    benunits = {"family": {"members": list(people), "would_claim_uc": True}}
    if home:
        people["grown"] = {"age": 26, "employment_income": 20_000}
        benunits["other"] = {"members": ["grown"], "would_claim_uc": False}
    households = {"home": {"members": list(people), "region": "WALES", **home}}

    def dated(entities):
        return {
            name: {k: v if k == "members" else {year: v} for k, v in values.items()}
            for name, values in entities.items()
        }

    simulation = Simulation(
        situation={
            "people": dated(people),
            "benunits": dated(benunits),
            "households": dated(households),
        }
    )
    lost = simulation.calculate("uc_income_reduction", year)[0]
    assert lost == pytest.approx(expected if year == 2021 else 0, abs=0.005)


def test_a_reform_of_the_years_rate_applies_from_april():
    path = "gov.dwp.universal_credit.standard_allowance.amount.COUPLE_OLD"
    reformed = simulate([(0, 2, 2, 0, "LONDON")], 2021, {path: {"2021": 600}})
    assert reductions(reformed, 2021)[0] == pytest.approx(2 * 1.25, abs=0.005)


def test_a_reform_of_the_year_applies_all_year():
    families = [(1_200, 1, 1, 12_000, "LONDON")]
    whole_year = {
        MEANS_TEST + "reduction_rate": {"2021": 0.4},
        MEANS_TEST + "work_allowance.with_housing": {"2021": 200},
    }
    reformed = reductions(simulate(families, 2021, whole_year), 2021)
    assert reformed[0] == pytest.approx(12 * 0.4 * 1_000 + april_rise(1, 1), abs=0.02)
    # 63% kept to the end of the year, as if the taper had not been cut.
    kept = {MEANS_TEST + "reduction_rate": {"2021": 0.63}}
    held = reductions(simulate(families, 2021, kept), 2021)
    expected = 0.63 * (908 + 6 * 907 + 5 * 865) + april_rise(1, 1)
    assert held[0] == pytest.approx(expected, abs=0.02)


def test_one_taper_all_year_still_meets_two_maximum_amounts():
    """With 63% kept all year, a single person of 40 with net earnings of 580 a
    month has 44.49 + 5 x 46.11 = 275.04 in the six periods with the uplift, and
    nothing after it. The taper changes nothing without earnings: 4,600 a year
    of Maternity Allowance, or 383.33 a month, leaves (409.89 - 383.33) + 5 x
    (411.51 - 383.33) = 167.46 either way."""
    kept = {MEANS_TEST + "reduction_rate": {"2021": 0.63}}
    families = [(580, 1, 0, 0, region) for region in REGIONS]
    award = simulate(families, 2021, kept).calculate("universal_credit", 2021)[::2]
    np.testing.assert_allclose(award, 275.04, atol=0.01)
    for reform in (None, kept):
        simulation = Simulation(
            situation={
                "people": {
                    "claimant": {
                        "age": {2021: 40},
                        "maternity_allowance": {2021: 4_600},
                    }
                }
            },
            reform=reform,
        )
        award = simulation.calculate("universal_credit", 2021)
        np.testing.assert_allclose(award, 167.46, atol=0.01)


def test_earnings_entered_for_people():
    """20,000 of pay leaves 17,262.16 after tax and National Insurance. The
    maximum is 12 x (324.84 + 282.50 + 500) + 6 x 86.67 = 13,808.10, less 1.62 +
    1.25 in the first period."""
    year = 2021
    simulation = Simulation(
        situation={
            "people": {
                "parent": {"age": {year: 35}, "employment_income": {year: 20_000}},
                "child": {"age": {year: 5}},
            },
            "benunits": {
                "family": {
                    "members": ["parent", "child"],
                    "would_claim_uc": {year: True},
                }
            },
            "households": {
                "home": {
                    "members": ["parent", "child"],
                    "region": {year: "SOUTH_EAST"},
                    "tenure_type": {year: "RENT_FROM_COUNCIL"},
                    "rent": {year: 6_000},
                }
            },
        }
    )
    net = 17_262.16 / 12
    assert net == pytest.approx(1_438.51, abs=0.005)
    # 63% of 1,146.51 is 722.30 and of 1,145.51 721.67; 55% of 1,103.51 is 606.93.
    expected = 722.30 + 1.62 + 1.25 + 6 * 721.67 + 5 * 606.93
    paid = simulation.calculate("uc_income_reduction", year)[0]
    assert paid == pytest.approx(expected, abs=0.01)
    award = simulation.calculate("universal_credit", year)[0]
    assert award == pytest.approx(5_718.26, abs=0.01)


def test_income_above_the_limit_leaves_exactly_nothing():
    """Pay far above the limit in every assessment period: no award at all, so
    Tax-Free Childcare stays: 250 for the 1,000 the parent pays in (CPA 2014
    s. 1(4))."""
    year = 2021
    pays = [55_000 + 137.31 * i for i in range(300)]
    people, benunits, households = {}, {}, {}
    for i, pay in enumerate(pays):
        people[f"a{i}"] = {
            "age": {year: 40},
            "employment_income": {year: pay},
            "weekly_hours": {year: 37.5},
        }
        people[f"c{i}"] = {"age": {year: 4}, "childcare_expenses": {year: 1_250}}
        members = [f"a{i}", f"c{i}"]
        benunits[f"b{i}"] = {"members": members, "would_claim_uc": {year: True}}
        households[f"h{i}"] = {
            "members": members,
            "region": {year: REGIONS[i % 4]},
            "tenure_type": {year: "RENT_FROM_COUNCIL" if i % 3 else "OWNED_OUTRIGHT"},
            "rent": {year: 4_801.37 + i if i % 3 else 0},
        }
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    award = simulation.calculate("uc_maximum_amount", year) - simulation.calculate(
        "uc_income_reduction", year
    )
    assert (np.asarray(award) == 0).all()
    assert not simulation.calculate("is_uc_entitled", year).any()
    top_up = np.asarray(simulation.calculate("tax_free_childcare", year))[1::2]
    np.testing.assert_allclose(top_up, 250, atol=0.01)


@pytest.mark.parametrize(
    "income, award, energy_payment",
    [
        # Net pay of 585 a month: 324.84 - 55% x 585 = 3.09 in December.
        ({"employment_income": 7_020}, 271.59, 200),
        # 650 a month: 409.89 - 409.50 = 0.39, five of 2.01, none after them.
        ({"employment_income": 7_800}, 10.44, 0),
        # 653.19 a month: 63% is 411.5097, to the penny all of 411.51.
        ({"employment_income": 7_838.28}, 0, 0),
        # A pension of 324.84 a month: six times the uplift of 86.67, less 1.62,
        # and none in December, to the penny.
        ({"private_pension_income": 3_898.08}, 518.40, 0),
        # A pension of 400 a month: 9.89, five periods of 11.51, none after them.
        ({"private_pension_income": 4_800}, 67.44, 0),
        ({"employment_income": 7_800, "universal_credit": 12}, 12, 200),
    ],
)
def test_northern_irelands_energy_payment_needs_an_award_in_december(
    income, award, energy_payment
):
    """SR 2022/28, Schedule: in receipt on a day from 13 to 19 December 2021."""
    year = 2021
    of_family = {k: {year: v} for k, v in income.items() if k == "universal_credit"}
    simulation = Simulation(
        situation={
            "people": {
                "claimant": {
                    "age": {year: 40},
                    **{k: {year: v} for k, v in income.items() if k not in of_family},
                }
            },
            "benunits": {
                "family": {
                    "members": ["claimant"],
                    "would_claim_uc": {year: True},
                    **of_family,
                }
            },
            "households": {
                "home": {"members": ["claimant"], "region": {year: "NORTHERN_IRELAND"}}
            },
        }
    )
    paid = simulation.calculate("universal_credit", year)[0]
    assert paid == pytest.approx(award, abs=0.01)
    if award == 0:
        assert paid == 0
    assert simulation.calculate("northern_ireland_energy_payment", year)[0] == (
        energy_payment
    )
