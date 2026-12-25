"""Severe Disablement Allowance after the overlapping benefits rules (#3409).

SI 1979/597 reg 4(5)(a) deducts a contributory benefit from a non-contributory
one, and reg 12 deducts the whole of it, except additional pension and
graduated retirement benefit, from Severe Disablement Allowance. Reg 6(1) and
Schedule 1 para 4 deduct a war widow's or widower's pension.

The rates are the basic rate plus the highest age-related addition in SSCBA
1992 Schedule 4 Part III, typed in here from each April's text. The model
gives every recipient that addition.
"""

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

WEEKLY_RATE = {
    2015: 74.65 + 11.15,
    2016: 74.65 + 11.15,
    2017: 75.40 + 11.25,
    2018: 77.65 + 11.60,
    2019: 79.50 + 11.90,
    2020: 80.85 + 12.10,
    2021: 81.25 + 12.15,
    2022: 83.75 + 12.55,
    2023: 92.20 + 13.80,
    2024: 98.40 + 14.70,
    2025: 100.05 + 14.95,
    2026: 103.85 + 15.50,
}
OVERLAPPING = [
    "state_pension",
    "incapacity_benefit",
    "maternity_allowance",
    "jsa_contrib",
    "esa_contrib",
    "widowed_parents_allowance",
    "war_widows_pension",
]
NOT_OVERLAPPING = ["iidb", "afcs", "private_pension_income"]
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


# Someone of 50 with the other benefits in every week of the year.
ALL_YEAR = {"age": 50, "sda_overlapping_benefit_weeks": 52}


def simulate(people, year, reform=None, together=False):
    """One simulation of people who each live alone, or all in one household
    as separate benefit units."""
    names = [f"p{i}" for i in range(len(people))]
    groups = [names] if together else [[name] for name in names]
    return Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in person.items()}
                for name, person in zip(names, people)
            },
            "benunits": {f"b{name}": {"members": [name]} for name in names},
            "households": {
                f"h{i}": {
                    "members": group,
                    "region": {year: REGIONS[i % len(REGIONS)]},
                }
                for i, group in enumerate(groups)
            },
        },
        reform=reform,
    )


@pytest.mark.parametrize("year", sorted(WEEKLY_RATE))
def test_contributory_benefits_reduce_the_allowance_in_every_year_and_nation(year):
    full = WEEKLY_RATE[year] * 52
    people = []
    expected = []
    for name in OVERLAPPING:
        # One nation for each amount: nothing, part of the award, and more
        # than the award.
        for amount, left in [(0, full), (1_000, full - 1_000), (full + 1, 0)]:
            people.append({**ALL_YEAR, "sda_reported": 1, name: amount})
            expected.append(left)
    result = simulate(people, year).calculate("sda", year)
    assert list(result) == pytest.approx(expected, abs=0.02)


def test_a_pensioner_gets_the_pension_and_pension_credit_instead():
    # Issue #3409: £9,000 of State Pension exceeds £119.35 x 52 = £6,206.20.
    person = {"age": 75, "state_pension_reported": 9_000}
    simulation = simulate([person, {**person, "sda_reported": 100}], 2026)
    assert list(simulation.calculate("sda", 2026)) == [0, 0]
    without, with_report = simulation.calculate("pension_credit", 2026)
    assert without > 0
    assert with_report == pytest.approx(without, abs=0.01)


def test_the_exact_limit_leaves_nothing_and_a_pound_less_leaves_a_pound():
    full = 119.35 * 52
    people = [
        {**ALL_YEAR, "sda_reported": 1, "incapacity_benefit": amount}
        for amount in (full, full - 1, full + 1)
    ]
    result = simulate(people, 2026).calculate("sda", 2026)
    assert list(result) == pytest.approx([0, 1, 0], abs=0.01)


def test_additional_pension_does_not_reduce_the_allowance():
    person = {
        **ALL_YEAR,
        "age": 85,
        "sda_reported": 1,
        "basic_state_pension": 2_000,
        "additional_state_pension": 3_000,
    }
    result = simulate([person], 2026).calculate("sda", 2026)
    assert list(result) == pytest.approx([119.35 * 52 - 2_000], abs=0.02)


def test_another_persons_benefit_does_not_reduce_the_allowance():
    # A second family in the same household holds the pension.
    people = [
        {"age": 50, "sda_reported": 1},
        {"age": 75, "state_pension": 12_000},
    ]
    result = simulate(people, 2026, together=True).calculate("sda", 2026)
    assert list(result) == pytest.approx([119.35 * 52, 0], abs=0.02)


def test_no_report_and_a_negative_report_pay_nothing():
    people = [
        {"age": 50, "sda_reported": 0},
        {"age": 50, "sda_reported": -5},
        {"age": 50, "sda_reported": 0, "incapacity_benefit": 3_000},
    ]
    assert list(simulate(people, 2026).calculate("sda", 2026)) == [0, 0, 0]


def test_entitlement_survives_a_payment_reduced_to_nil():
    person = {"age": 50, "sda_reported": 1, "incapacity_benefit": 8_000}
    simulation = simulate([person], 2026)
    assert simulation.calculate("sda", 2026)[0] == 0
    assert simulation.calculate("sda_pre_overlap", 2026)[0] == pytest.approx(
        119.35 * 52, abs=0.02
    )


def test_a_reform_to_the_rate_moves_the_balance():
    reform = {"gov.dwp.sda.maximum": {"2026": 200}}
    person = {**ALL_YEAR, "sda_reported": 1, "incapacity_benefit": 1_400}
    result = simulate([person], 2026, reform=reform).calculate("sda", 2026)
    assert list(result) == pytest.approx([200 * 52 - 1_400], abs=0.02)


def test_reduced_rate_limits_undated_esa():
    reform = {"gov.dwp.sda.maximum": {"2026": 20}}
    people = [
        {
            "age": 50,
            "sda_reported": 1,
            "esa_contrib": rate * 10,
            "sda_overlapping_benefit_weeks": weeks,
        }
        for rate in (95.55, 145.90)
        for weeks in (0, 10)
    ]
    result = simulate(people, 2026, reform=reform).calculate("sda", 2026)
    # Support group maximum £95.55 + £50.35. Ten known weeks leave £840.
    assert list(result) == pytest.approx(
        [1040 - 955.50 * 40 / 145.90, 840, 640, 840], abs=0.01
    )
    assert all(abs(paid - 840) <= 200.01 for paid in result)


amounts = st.one_of(
    st.just(0),
    st.floats(0, 9_000, allow_nan=False).map(lambda amount: round(amount, 2)),
)


@settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    year=st.sampled_from(sorted(WEEKLY_RATE)),
    people=st.lists(
        st.fixed_dictionaries(
            {
                "age": st.integers(40, 90),
                "sda_reported": st.sampled_from([0, 1, 4_000]),
                "sda_overlapping_benefit_weeks": st.just(52),
                **{name: amounts for name in OVERLAPPING + NOT_OVERLAPPING},
            }
        ),
        min_size=8,
        max_size=30,
    ),
)
def test_the_balance_is_the_award_less_only_the_overlapping_benefits(year, people):
    # This arithmetic invariant assumes every payment covers every week.
    # A union of 52 weeks alone no longer establishes that premise.
    dated = [
        {**person, **{f"sda_{name}_weeks": 52 for name in OVERLAPPING}}
        for person in people
    ]
    result = simulate(dated, year).calculate("sda", year)
    for person, paid in zip(people, result):
        award = WEEKLY_RATE[year] * 52 if person["sda_reported"] > 0 else 0
        overlap = sum(person[name] for name in OVERLAPPING)
        assert paid == pytest.approx(max(award - overlap, 0), abs=0.03)


def test_a_negative_input_does_not_offset_another_benefit():
    person = {
        **ALL_YEAR,
        "sda_reported": 1,
        "incapacity_benefit": -5_000,
        "maternity_allowance": 5_000,
    }
    result = simulate([person], 2026).calculate("sda", 2026)
    assert list(result) == pytest.approx([119.35 * 52 - 5_000], abs=0.02)


@pytest.mark.parametrize("year", [2015, 2021, 2026])
@pytest.mark.parametrize("pension", [2_000, 9_000])
def test_reducing_the_allowance_does_not_bring_back_a_carer_benefit(year, pension):
    # Reg 12 takes the unreduced allowance off Carer's Allowance.
    carer = {
        "age": 60,
        "care_hours": 40,
        "carers_allowance_reported": 1,
        "sda_reported": 1,
        "war_widows_pension": pension,
    }
    simulation = simulate([carer] * 4, year)
    assert not simulation.calculate("carers_allowance", year).any()
    # The current Scottish list takes off paid SDA and omits the pension.
    # £9,000 of undated pension leaves £6,206.20 - £6,000 of SDA.
    expected = 4_495.40 - 206.20 if year == 2026 and pension == 9_000 else 0
    assert list(simulation.calculate("carer_support_payment", year)) == pytest.approx(
        [0, 0, expected, 0], abs=0.01
    )
    # Keep the joint-policy check with the separate war pension change
    # explicitly switched on. The current Scottish list omits that pension.
    simulation = simulate([carer] * 4, year, reform=WITH_WAR_PENSION)
    for variable in ("carers_allowance", "carer_support_payment"):
        assert not simulation.calculate(variable, year).any()


def test_a_small_award_comes_off_a_carer_benefit_once():
    carer = {"age": 50, "care_hours": 40, "carers_allowance_reported": 1}
    reform = {"gov.dwp.sda.maximum": {"2026": 20}}
    simulation = simulate([{**carer, "sda_reported": 1}] * 4, 2026, reform=reform)
    paid = simulation.calculate("carers_allowance", 2026) + simulation.calculate(
        "carer_support_payment", 2026
    )
    assert list(paid) == pytest.approx([(86.45 - 20) * 52] * 4, abs=0.02)
    entered = simulate([{**carer, "sda": 2_000}], 2026)
    assert entered.calculate("carers_allowance", 2026)[0] == pytest.approx(
        86.45 * 52 - 2_000, abs=0.02
    )


CARER_ON_SDA = {"age": 50, "care_hours": 40, "sda_reported": 1}


def carer_benefits(people, year=2026, reform=None):
    simulation = simulate(people, year, reform)
    return list(
        simulation.calculate("carers_allowance", year)
        + simulation.calculate("carer_support_payment", year)
    )


def test_abolishing_the_allowance_restores_the_carer_benefits():
    # £86.45 x 52 = £4,495.40.
    people = [CARER_ON_SDA] * 4 + [{**CARER_ON_SDA, "maternity_allowance": 1_000}] * 4
    assert carer_benefits(people) == [0] * 8

    class abolish(Reform):
        def apply(self):
            self.neutralize_variable("sda")

    assert carer_benefits(people, reform=abolish) == pytest.approx(
        [4_495.40] * 4 + [3_495.40] * 4, abs=0.01
    )


@pytest.mark.parametrize("entered", [{}, {"sda_pre_overlap": 6_206.20}])
def test_abolishing_the_allowance_ends_the_childcare_it_opens(entered):
    # A parent out of work counts as working for Tax-Free Childcare while
    # entitled to the allowance (SI 2015/448 reg. 13(1)(b)(ii)). £8,000 of
    # costs brings £1,600 for a child, and nothing once it is abolished.
    situation = {
        "people": {
            "ill": {"age": {2026: 50}, "sda_reported": {2026: 1}},
            "worker": {"age": {2026: 45}, "employment_income": {2026: 55_000}},
            "child": {"age": {2026: 6}, "childcare_expenses": {2026: 8_000}},
        },
        "benunits": {
            "family": {
                "members": ["ill", "worker", "child"],
                "would_claim_tfc": {2026: True},
            }
        },
        "households": {
            "home": {
                "members": ["ill", "worker", "child"],
                "region": {2026: "LONDON"},
            }
        },
    }
    situation["people"]["ill"].update({k: {2026: v} for k, v in entered.items()})

    class abolish(Reform):
        def apply(self):
            self.neutralize_variable("sda")

    paid = [
        Simulation(situation=situation, reform=reform)
        .calculate("tax_free_childcare", 2026)
        .sum()
        for reform in (None, abolish)
    ]
    assert paid == [1_600, 0]


@pytest.mark.parametrize("amount, left", [(0, 4_495.40), (2_000, 2_495.40)])
def test_an_amount_entered_beside_a_report_is_the_one_deducted(amount, left):
    people = [{**CARER_ON_SDA, "sda": amount}] * 4
    assert carer_benefits(people) == pytest.approx([left] * 4, abs=0.01)


def test_two_benefits_that_equal_the_allowance_leave_exactly_nothing():
    # Annual approximation only. The total alone cannot prove the periods.
    # £1,695.88 + £4,510.32 = £119.35 x 52.
    split = {"war_widows_pension": 1_695.88, "maternity_allowance": 4_510.32}
    less = {**split, "maternity_allowance": 4_510.31}
    people = [{**ALL_YEAR, "sda_reported": 1, **facts} for facts in (split, less)]
    result = simulate(people, 2026).calculate("sda", 2026)
    assert result[0] == 0
    assert result[1] == pytest.approx(0.01, abs=0.005)


def test_a_reformed_list_can_name_a_familys_benefit():
    path = "gov.dwp.sda.overlapping_benefits"
    simulation = Simulation(
        situation={
            "people": {"p": {"age": {2026: 50}, "sda_reported": {2026: 1}}},
            "benunits": {"b": {"members": ["p"], "child_benefit": {2026: 1_000}}},
            "households": {"h": {"members": ["p"]}},
        },
        reform={path: {"2026": ["child_benefit"]}},
    )
    assert simulation.calculate("sda", 2026)[0] == pytest.approx(5_206.20, abs=0.01)


def weekly_rules(weeks, *weekly, rate=119.35):
    """The allowance left for a year in which other benefits are paid at
    ``weekly`` rates for ``weeks`` weeks."""
    return (52 - weeks) * rate + weeks * max(rate - sum(weekly), 0)


@pytest.mark.parametrize(
    "benefits, weeks, left",
    [
        # New State Pension of £241.30 for the last 20 weeks: 32 x £119.35.
        ({"state_pension_reported": 4_826}, 20, 3_819.20),
        # 39 weeks of Maternity Allowance at £150: 13 x £119.35.
        ({"maternity_allowance": 5_850}, 39, 1_551.55),
        # 26 weeks at £95.55, less than the allowance: 26 x £23.80 more.
        ({"jsa_contrib": 2_484.30}, 26, 3_721.90),
        # A day is a seventh of a week (reg. 14).
        ({"maternity_allowance": 150 / 7}, 1 / 7, 6_206.20 - 119.35 / 7),
        # More weeks than a year has are a year.
        ({"incapacity_benefit": 9_000}, 60, 0),
        # Two benefits in the same 10 weeks, each under the allowance.
        ({"incapacity_benefit": 900, "war_widows_pension": 900}, 10, 5_012.70),
    ],
)
def test_benefits_for_part_of_the_year_leave_the_other_weeks(benefits, weeks, left):
    person = {
        "age": 66,
        "sda_reported": 1,
        "sda_overlapping_benefit_weeks": weeks,
        **benefits,
    }
    result = simulate([person] * 4, 2026).calculate("sda", 2026)
    assert list(result) == pytest.approx([left] * 4, abs=0.02)


# The highest weekly rate of each benefit in 2026-27, or a little above it.
HIGHEST_WEEKLY = {
    "state_pension_reported": 241.30,
    "maternity_allowance": 194.32,
    "jsa_contrib": 95.55,
    "esa_contrib": 145.90,
    "widowed_parents_allowance": 156.65,
    # With the supplement for a death before 1973 (188.15 + 125.87).
    "war_widows_pension": 314.02,
    # Long-term, with the highest age addition and an adult dependant.
    "incapacity_benefit": 247.25,
}


@settings(
    max_examples=4,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(
    cases=st.lists(
        st.tuples(
            st.dictionaries(
                st.sampled_from(sorted(HIGHEST_WEEKLY)),
                st.floats(0.05, 1),
                min_size=1,
                max_size=2,
            ),
            st.integers(1, 52),
        ),
        min_size=20,
        max_size=40,
    )
)
def test_without_the_weeks_no_one_is_further_from_the_rules_than_the_full_award(cases):
    # On main the allowance was always paid in full.
    people, right = [], []
    for shares, weeks in cases:
        if "maternity_allowance" in shares:
            weeks = min(weeks, 39)
        weekly = {name: HIGHEST_WEEKLY[name] * share for name, share in shares.items()}
        people.append(
            {
                "age": 66,
                "sda_reported": 1,
                **{name: rate * weeks for name, rate in weekly.items()},
            }
        )
        right.append(weekly_rules(weeks, *weekly.values()))
    result = simulate(people, 2026).calculate("sda", 2026)
    for person, paid, expected in zip(people, result, right):
        assert abs(paid - expected) <= 119.35 * 52 - expected + 0.05, person


@pytest.mark.parametrize(
    "age, benefits, right, paid",
    [
        # 20 weeks of the full new State Pension: 32 x 119.35 is left.
        (66, {"state_pension_reported": 4_826}, 3_819.20, 3_819.20),
        # With a protected payment of 150 a week, 391.30 x 20 = 7,826. The
        # model takes 7,826 / 241.30 = 32.43 weeks, not 20.
        (66, {"state_pension_reported": 7_826}, 3_819.20, 2_335.36),
        # Reached years ago: twice the allowance for each of 20 weeks.
        (75, {"state_pension_reported": 4_826}, 3_819.20, 1_432.20),
        # 15 weeks at 314.02, of which two thirds comes off: 3,140.20.
        (60, {"war_widows_pension": 4_710.30}, 4_415.95, 3_066.00),
        # 24 weeks at 247.25, of which 80% comes off: 4,747.20.
        (60, {"incapacity_benefit": 5_934}, 3_341.80, 1_459.00),
        # An old State Pension all year: 0.25 a week of it is the age addition,
        # which doesn't overlap, so 6,206.20 leaves 13.00.
        (85, {"state_pension_reported": 6_206.20}, 13, 13),
    ],
)
def test_undated_benefits_above_twice_the_allowance(age, benefits, right, paid):
    person = {"age": age, "sda_reported": 1, **benefits}
    result = simulate([person], 2026).calculate("sda", 2026)[0]
    assert result == pytest.approx(paid, abs=0.02)
    assert abs(result - right) <= 6_206.20 - right + 0.01


def test_undated_amounts_that_must_cover_most_of_the_year():
    # £5,850 of Maternity Allowance is for 39 weeks at most, so 13 are left:
    # £1,551.55. A pensioner on £9,000 has more than the allowance all year.
    people = [
        {"age": 30, "sda_reported": 1, "maternity_allowance": 5_850},
        {"age": 75, "sda_reported": 1, "state_pension_reported": 9_000},
    ]
    result = simulate(people, 2026).calculate("sda", 2026)
    assert list(result) == pytest.approx([1_551.55, 0], abs=0.02)


def test_scotland_deducts_the_allowance_paid():
    # SSI 2023/302 reg. 16(2)(a): "the amount of the overlapping benefit paid".
    # With an allowance of £20 a week, £520 of ESA leaves £520 of it:
    # £4,495.40 - £520 - £520. For Carer's Allowance reg. 12 takes off the whole
    # £1,040.
    reform = {"gov.dwp.sda.maximum": {"2026": 20}}
    carer = {**CARER_ON_SDA, "sda_overlapping_benefit_weeks": 52, "esa_contrib": 520}
    simulation = simulate([carer] * 4, 2026, reform=reform)
    assert list(simulation.calculate("sda", 2026)) == pytest.approx([520] * 4)
    paid = simulation.calculate("carers_allowance", 2026) + simulation.calculate(
        "carer_support_payment", 2026
    )
    scotland = [3_455.40 if region == "SCOTLAND" else 2_935.40 for region in REGIONS]
    assert list(paid) == pytest.approx(scotland, abs=0.02)


WITH_WAR_PENSION = {
    "gov.social_security_scotland.carer_support_payment.overlapping_benefits": {
        "2026": ["sda", "war_widows_pension"]
    }
}


@pytest.mark.parametrize("pension", [188.15 * 10, 314.02 * 15, -1_000, 1_000])
def test_scottish_carer_without_sda_keeps_main_payment(pension):
    carer = {
        "age": 55,
        "care_hours": 40,
        "would_claim_carers_allowance": True,
        "war_widows_pension": pension,
    }
    simulation = simulate([carer] * 4, 2026)
    i = REGIONS.index("SCOTLAND")
    assert simulation.calculate("carer_support_payment", 2026)[i] == pytest.approx(
        86.45 * 52, abs=0.01
    )
    assert simulation.calculate("scottish_carer_supplement", 2026)[i] == pytest.approx(
        11.70 * 52, abs=0.01
    )


def test_a_war_widows_pension_comes_off_carer_support_payment():
    # Reg. 16(3)(g): £4,495.40 - £1,000.
    carer = {
        "age": 50,
        "care_hours": 40,
        "would_claim_carers_allowance": True,
        "war_widows_pension": 1_000,
    }
    simulation = simulate([carer] * 4, 2026, reform=WITH_WAR_PENSION)
    paid = simulation.calculate("carer_support_payment", 2026)
    assert paid[REGIONS.index("SCOTLAND")] == pytest.approx(3_495.40, abs=0.01)


def test_additional_pension_in_widowed_parents_allowance_stays():
    # £5,200 with £1,040 of additional pension: £6,206.20 - £4,160.
    parent = {
        **ALL_YEAR,
        "sda_reported": 1,
        "widowed_parents_allowance": 5_200,
    }
    split = {**parent, "widowed_parents_allowance_additional_pension": 1_040}
    result = simulate([parent, split], 2026).calculate("sda", 2026)
    assert list(result) == pytest.approx([1_006.20, 2_046.20], abs=0.02)


def test_successive_maternity_allowance_and_jsa():
    person = {
        "age": 45,
        "sda_reported": 1,
        "maternity_allowance": 150 * 39,
        "jsa_contrib": 95.55 * 13,
    }
    durations = {"sda_maternity_allowance_weeks": 39, "sda_jsa_contrib_weeks": 13}
    people = [
        person,
        {**person, **durations},
        {**person, **ALL_YEAR},
        {**person, **ALL_YEAR, **durations},
    ]
    result = simulate(people, 2026).calculate("sda", 2026)
    assert list(result) == pytest.approx(
        [13 * 119.35] + [13 * (119.35 - 95.55)] * 3, abs=0.01
    )


def test_two_durations_determine_shared_weeks():
    # Ten weeks at £100 and five at £90, with three shared weeks.
    person = {
        "age": 50,
        "sda_reported": 1,
        "incapacity_benefit": 1000,
        "sda_incapacity_benefit_weeks": 10,
        "war_widows_pension": 450,
        "sda_war_widows_pension_weeks": 5,
        "sda_overlapping_benefit_weeks": 12,
    }
    paid = simulate([person], 2026).calculate("sda", 2026)
    assert paid[0] == pytest.approx(40 * 119.35 + 7 * 19.35 + 2 * 29.35, abs=0.01)


def test_combined_duration_does_not_spread_a_short_pension_over_the_year():
    person = {
        "age": 55,
        "sda_reported": 1,
        "war_widows_pension": 314.02 * 15,
        "esa_contrib": 37,
        "sda_overlapping_benefit_weeks": 52,
    }
    dated = {**person, "sda_esa_contrib_weeks": 37, "sda_war_widows_pension_weeks": 15}
    estimate, exact = simulate([person, dated], 2026).calculate("sda", 2026)
    right = 37 * (119.35 - 1)
    assert exact == pytest.approx(right, abs=0.01)
    assert abs(estimate - right) <= 6206.20 - right + 0.01
