"""War widow's pension reduces the carer benefits (#3426).

SI 1979/597 reg 6(1), reg 12 and Sch 1 para 4 deduct it from Carer's
Allowance. SSI 2023/302 reg 16(2) and (3) deduct it from Carer Support
Payment, which replaces Carer's Allowance in Scotland.
"""

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

# SSCBA 1992 Schedule 4 Part III para 4, 15 April each year.
WEEKLY_RATE = {
    2015: 62.10,
    2016: 62.10,
    2017: 62.70,
    2018: 64.60,
    2019: 66.15,
    2020: 67.25,
    2021: 67.60,
    2022: 69.70,
    2023: 76.75,
    2024: 81.90,
    2025: 83.30,
    2026: 86.45,
}
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
CARER = {"age": 50, "care_hours": 40, "carers_allowance_reported": 1}


def left_after(pension, other, full, region):
    """Northern Ireland's own regulations can't be read yet, so there only the
    other benefits come off, as on main (#3426)."""
    if region == "NORTHERN_IRELAND":
        pension = 0
    return max(full - max(pension, 0) - other, 0)


def paid(people, year, regions, reform=None):
    """Both carer benefits together, for people who each live alone."""
    names = [f"p{i}" for i in range(len(people))]
    simulation = Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in person.items()}
                for name, person in zip(names, people)
            },
            "benunits": {f"b{name}": {"members": [name]} for name in names},
            "households": {
                f"h{name}": {"members": [name], "region": {year: region}}
                for name, region in zip(names, regions)
            },
        },
        reform=reform,
    )
    total = simulation.calculate("carers_allowance", year) + simulation.calculate(
        "carer_support_payment", year
    )
    return simulation, list(total)


@pytest.mark.parametrize("year", sorted(WEEKLY_RATE))
def test_the_pension_comes_off_in_every_year_and_nation(year):
    full = WEEKLY_RATE[year] * 52
    # Nothing, a negative amount, part, exactly all, and more than all.
    pensions = [0, -100, 1_000, full, full + 1]
    people = [{**CARER, "war_widows_pension": p} for p in pensions for _ in REGIONS]
    _, total = paid(people, year, REGIONS * len(pensions))
    expected = [left_after(p, 0, full, region) for p in pensions for region in REGIONS]
    assert total == pytest.approx(expected, abs=0.02)


def test_carer_in_the_issue_keeps_entitlement():
    people = [{**CARER, "war_widows_pension": pension} for pension in (3_000, 9_000)]
    simulation, total = paid(people, 2026, ["LONDON"] * 2)
    assert total == pytest.approx([1_495.40, 0], abs=0.02)
    assert simulation.calculate("is_entitled_to_carer_benefit", 2026).all()


def test_a_negative_input_does_not_offset_another_benefit():
    person = {**CARER, "war_widows_pension": -1_000, "incapacity_benefit": 3_000}
    _, total = paid([person] * 4, 2026, REGIONS)
    assert total == pytest.approx([1_495.40] * 4, abs=0.02)


def test_a_war_disablement_pension_does_not_reduce_it():
    people = [{**CARER, "afcs": 3_000}] * 4
    _, total = paid(people, 2026, REGIONS)
    assert total == pytest.approx([86.45 * 52] * 4, abs=0.02)


def test_a_reform_to_the_rate():
    reform = {"gov.dwp.carers_allowance.rate": {"2026": 100}}
    people = [{**CARER, "war_widows_pension": 3_000}]
    _, total = paid(people, 2026, ["LONDON"], reform=reform)
    assert total == pytest.approx([2_200], abs=0.02)


@settings(
    max_examples=5,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(
    year=st.sampled_from(sorted(WEEKLY_RATE)),
    cases=st.lists(
        st.tuples(
            st.integers(0, 12_000), st.integers(0, 6_000), st.sampled_from(REGIONS)
        ),
        min_size=5,
        max_size=30,
    ),
)
def test_drawn_carers(year, cases):
    people = [
        {**CARER, "war_widows_pension": pension, "incapacity_benefit": other}
        for pension, other, _ in cases
    ]
    _, total = paid(people, year, [region for _, _, region in cases])
    full = WEEKLY_RATE[year] * 52
    expected = [
        left_after(pension, other, full, region) for pension, other, region in cases
    ]
    assert total == pytest.approx(expected, abs=0.03)


@pytest.mark.parametrize(
    "region, programme",
    [
        ("LONDON", "gov.dwp.carers_allowance"),
        ("SCOTLAND", "gov.social_security_scotland.carer_support_payment"),
    ],
)
def test_a_reformed_list_can_name_a_familys_benefit(region, programme):
    # £1,000 of Child Benefit, entered for the family, comes off the carer.
    reform = {f"{programme}.overlapping_benefits": {"2026": ["child_benefit"]}}
    simulation = Simulation(
        situation={
            "people": {"p": {key: {2026: value} for key, value in CARER.items()}},
            "benunits": {"b": {"members": ["p"], "child_benefit": {2026: 1_000}}},
            "households": {"h": {"members": ["p"], "region": {2026: region}}},
        },
        reform=reform,
    )
    total = sum(
        simulation.calculate(name, 2026)[0]
        for name in ["carers_allowance", "carer_support_payment"]
    )
    assert total == pytest.approx(86.45 * 52 - 1_000, abs=0.01)


def test_a_pension_for_part_of_the_year_comes_off_in_its_own_weeks():
    """£188.15 a week for the last 24 weeks of 2026-27 (SI 2006/606 Sch. 2). It is
    more than £86.45, so nothing is due in those weeks, and 28 x £86.45 =
    £2,420.60 in the others. At £50 a week, 24 x (£86.45 - £50) = £874.80 more.
    Beside £10 a week of incapacity benefit all year, 28 x £76.45 + 24 x £26.45."""
    part = {**CARER, "war_widows_pension_weeks": 24}
    people = [
        {**part, "war_widows_pension": 188.15 * 24},
        {**part, "war_widows_pension": 50 * 24},
        {**part, "war_widows_pension": 50 * 24, "incapacity_benefit": 10 * 52},
        {**part, "war_widows_pension": 0},
        # No weeks, more than a year of them, and fewer than none.
        {**part, "war_widows_pension": 3_000, "war_widows_pension_weeks": 0},
        {**part, "war_widows_pension": 3_000, "war_widows_pension_weeks": 60},
        {**part, "war_widows_pension": 3_000, "war_widows_pension_weeks": -5},
    ]
    left = [2_420.60, 3_295.40, 2_775.40, 4_495.40, 4_495.40, 1_495.40, 4_495.40]
    rows = [person for person in people for _ in REGIONS]
    simulation, total = paid(rows, 2026, REGIONS * len(people))
    expected = [amount for amount in left for _ in REGIONS]
    # Northern Ireland: nothing comes off but the £520 of incapacity benefit.
    expected[3::4] = [4_495.40, 4_495.40, 3_975.40] + [4_495.40] * 4
    assert total == pytest.approx(expected, abs=0.02)
    # The Scottish Carer Supplement, £11.70 a week, only where a payment is left.
    supplement = simulation.calculate("scottish_carer_supplement", 2026)
    weeks = [28, 52, 52, 52, 52, 52, 52]
    assert list(supplement[2::4]) == pytest.approx(
        [11.70 * count for count in weeks], abs=0.02
    )


def test_the_weeks_apply_to_their_own_year_only():
    """The pension carries on into 2027-28 at more than the carer's rate, for the
    whole year, so nothing is left."""
    person = {**CARER, "war_widows_pension_reported": 188.15 * 52}
    names = ["war_widows_pension_weeks"]
    simulation, total = paid([{**person, names[0]: 24}], 2026, ["LONDON"])
    assert total == pytest.approx([2_420.60], abs=0.02)
    assert simulation.calculate("carers_allowance_pre_overlap", 2027)[0] > 0
    assert simulation.calculate("carers_allowance", 2027).tolist() == [0]


@pytest.mark.parametrize("region", REGIONS)
def test_weeks_entered_for_one_person_leave_others_with_the_whole_year(region):
    """The other has £3,000 for the whole year: 52 x £86.45 - £3,000 = £1,495.40."""
    people = [
        {**CARER, "war_widows_pension": 188.15 * 24, "war_widows_pension_weeks": 24},
        {**CARER, "war_widows_pension": 3_000},
    ]
    for order, left in ((1, [2_420.60, 1_495.40]), (-1, [1_495.40, 2_420.60])):
        if region == "NORTHERN_IRELAND":
            left = [4_495.40] * 2
        _, total = paid(people[::order], 2026, [region] * 2)
        assert total == pytest.approx(left, abs=0.02)


def test_a_negative_benefit_pays_nobody_without_a_pension():
    """No war pension here. On main an incapacity benefit entered as -£500 paid
    £500 of each carer benefit to someone who isn't a carer, and added £500 to a
    carer's allowance."""
    people = [{"age": 50, "incapacity_benefit": -500}] * 4
    people += [{**CARER, "incapacity_benefit": -500}] * 4
    simulation, total = paid(people, 2026, REGIONS * 2)
    assert total == pytest.approx([0] * 4 + [4_495.40] * 4, abs=0.02)
    entitled = simulation.calculate("is_entitled_to_carer_benefit", 2026)
    assert entitled.tolist() == [False] * 4 + [True] * 4


def test_combined_overlap_leaves_no_payable_week():
    person = {
        **CARER,
        "war_widows_pension": 39.33 * 52,
        "incapacity_benefit": 47.12 * 52,
    }
    sim, _ = paid([person], 2026, ["SCOTLAND"])
    assert sim.calculate("carer_support_payment", 2026)[0] == 0
    assert sim.calculate("scottish_carer_supplement", 2026)[0] == 0


@pytest.mark.parametrize(
    "region, benefit",
    [("SCOTLAND", "carer_support_payment"), ("WALES", "carers_allowance")],
)
def test_full_year_pension_during_thirteen_week_award(region, benefit):
    # SI 2006/606 Schedule 2 Part II Table 5, childless spouse under 40.
    person = {
        "age": 35,
        f"{benefit}_pre_overlap": 13 * 86.45,
        "war_widows_pension": 52 * 45.07,
    }
    sim, _ = paid([person], 2026, [region])
    assert sim.calculate(benefit, 2026)[0] == pytest.approx(
        13 * (86.45 - 45.07), abs=0.005
    )
    if region == "SCOTLAND":
        assert sim.calculate("scottish_carer_supplement", 2026)[0] == pytest.approx(
            13 * 11.70, abs=0.005
        )


@pytest.mark.parametrize(
    "region, benefit",
    [("SCOTLAND", "carer_support_payment"), ("WALES", "carers_allowance")],
)
def test_partial_periods_with_unknown_coincidence(region, benefit):
    person = {
        "age": 50,
        f"{benefit}_pre_overlap": 13 * 86.45,
        "war_widows_pension": 24 * 188.15,
        "war_widows_pension_weeks": 24,
        "incapacity_benefit": 100,
    }
    sim, _ = paid([person], 2026, [region])
    # Keep main's deduction for the other benefit when dates are missing.
    assert sim.calculate(benefit, 2026)[0] == pytest.approx(13 * 86.45 - 100, abs=0.005)
    if region == "SCOTLAND":
        assert sim.calculate("scottish_carer_supplement", 2026)[0] == pytest.approx(
            13 * 11.70, abs=0.005
        )


def test_taper_and_partial_pension_have_unknown_coincidence():
    person = {
        **CARER,
        "employment_income": 13_000,
        "war_widows_pension": 24 * 188.15,
        "war_widows_pension_weeks": 24,
    }
    sim, total = paid([person], 2030, ["WALES"])
    # The pension may end before the projected October start of the taper.
    assert total[0] > 0
    assert total[0] == sim.calculate("carers_allowance_pre_overlap", 2030)[0]


def test_unknown_award_duration_keeps_other_deductions():
    person = {
        "age": 35,
        "carer_support_payment_pre_overlap": 1_000,
        "incapacity_benefit": 100,
        "war_widows_pension": 52 * 45.07,
    }
    sim, _ = paid([person], 2026, ["SCOTLAND"])
    assert sim.calculate("carer_support_payment", 2026)[0] == pytest.approx(
        900, abs=0.005
    )


@pytest.mark.parametrize("weeks", [0, 26, 52])
def test_election_counts_only_weeks_with_war_pension(weeks):
    from policyengine_uk.tests.test_uc_carer_element_order import (
        in_every_order,
        mixed_age_carers,
    )

    people = mixed_age_carers(11_500, 4_000)
    people["head"].update(war_widows_pension=5_000, war_widows_pension_weeks=weeks)
    # SI 1979/597 reg 6. Only when no weeks remain does the UC
    # gain of 12 x (666.97 + 429.80 + 209.34) - 15,500 win.
    for row in in_every_order(people, ["carers_allowance", "universal_credit"]):
        assert row["carers_allowance"]["head"] == pytest.approx(
            (52 - weeks) * 86.45, abs=0.01
        )
        assert row["carers_allowance"]["partner"] == 0
        assert row["universal_credit"] == pytest.approx(
            173.32 if weeks == 52 else 0, abs=0.01
        )
