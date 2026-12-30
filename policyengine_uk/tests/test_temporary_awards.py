"""Annual UC awards when a temporary exemption ends."""

import pytest

from policyengine_uk import Simulation


def trader(year, profit, startup):
    return {
        "age": {year: 35},
        "self_employment_income": {year: profit, year + 1: profit},
        "hours_worked": {year: 1_900},
        "employment_status": {year: "FT_SELF_EMPLOYED"},
        "uc_is_in_startup_period": startup,
    }


def singles(year, people, regions, reform=None):
    return Simulation(
        reform=reform,
        situation={
            "people": people,
            "benunits": {
                name: {"members": [name], "would_claim_uc": {year: True}}
                for name in people
            },
            "households": {
                name: {"members": [name], "region": {year: region}}
                for name, region in zip(people, regions, strict=True)
            },
        },
    )


@pytest.mark.parametrize(
    "fact, award_2021",
    [
        # A start-up period running on 13 March 2020 kept its remaining months for
        # after the floor returned (SI 2021/807 reg 2(2)(b)): the award lasts.
        # SI 2021/1283 regs 1-2 and SR 2021/302. £4,000/12 at 63%
        # gives £210, then 55% gives £183.33 under reg 6(1).
        ("uc_is_in_startup_period", 4_418.10 - 8 * 210 - 4 * 183.33),
        # SI 2021/807 and SR 2021/209 reg 2(2): both exemptions have ended.
        # An August decision leaves April to August at 5 x (£411.51 - £210).
        ("uc_is_adopter_in_first_year", 5 * (324.84 + 86.67 - 0.63 * 4_000 / 12)),
        (
            "uc_is_responsible_foster_parent_of_child_under_one",
            5 * (324.84 + 86.67 - 0.63 * 4_000 / 12),
        ),
    ],
)
def test_an_entry_for_2019_through_the_suspension_of_the_floor(fact, award_2021):
    regions = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
    person = trader(2019, 4_000, {})
    del person["uc_is_in_startup_period"]
    person["self_employment_income"] = dict.fromkeys(range(2019, 2023), 4_000)
    people = {region: {**person, fact: {2019: True}} for region in regions}
    sim = singles(2019, people, regions)
    # SI 2020/371 reg 2 and SR 2020/53: no floor in 2020-21. In 2022-23 the floor
    # leaves no award.
    awards = {2020: 12 * 409.89 - 0.63 * 4_000, 2021: award_2021, 2022: 0}
    for year, award in awards.items():
        assert sim.calculate("universal_credit", year).tolist() == pytest.approx(
            [award] * 4, abs=0.01
        )
    # False, entered on purpose, ends it.
    ended = {region: {**person, fact: {2019: True, 2020: False}} for region in regions}
    assert not singles(2019, ended, regions).calculate(fact, 2021).any()


@pytest.mark.parametrize("year, award", [(2026, 2_898.80), (2027, 3_047.45)])
def test_october_entry_preserves_other_homes_two_year_exemption(year, award):
    first = trader(2026, 4_000, {"year:2026:2": True})
    del first["self_employment_income"][2027]  # Allow normal profit uprating.
    people = {"first": first, "second": trader(2026, 4_000, {f"{year}-10": True})}
    del people["second"]["self_employment_income"][2027]
    sim = singles(2026, people, ["LONDON"] * 2)
    assert sim.calculate("universal_credit", year)[0] == pytest.approx(award, abs=0.01)


def test_the_february_2023_award_is_entered_where_the_exemption_has_ended():
    # The floor returns in 2023-24, so there is no award for the £300 and £299
    # payments. The £301 went by an award in February 2023 (2023 Act s. 1, SI
    # 2023/361 reg 2), which an annual award can't show.
    people = {
        "ended": trader(2022, 1, {2022: True}),
        "ended, February entered": trader(2022, 1, {2022: True}),
        "both years": trader(2022, 1, {2022: True, 2023: True}),
        "never": trader(2022, 1, {2022: False}),
    }
    simulation = singles(2022, people, ["SCOTLAND"] * 4)
    february = "cost_of_living_payment_february_2023_award"
    states = simulation.tax_benefit_system.variables[february].possible_values
    entered = [states.NOT_ENTERED, states.HAD_AWARD, *[states.NOT_ENTERED] * 2]
    simulation.set_input(february, 2023, [state.name for state in entered])
    payment = simulation.calculate("cost_of_living_means_tested_payment", 2023)
    assert payment.tolist() == [0, 301, 301 + 300 + 299, 0]
    assert simulation.calculate("universal_credit", 2022)[0] == pytest.approx(
        12 * 334.91 - 0.55, abs=0.01
    )
    assert simulation.calculate("universal_credit", 2023)[0] == 0


def test_student_foster_placement_ends_or_continues_after_first_birthday():
    infant = "uc_is_responsible_foster_parent_of_child_under_one"
    placement = "uc_is_foster_parent_or_new_friend_or_family_carer"
    student = {
        "age": {2026: 25},
        "current_education": {2026: "TERTIARY"},
        "is_in_full_time_education": {2026: True},
        infant: {2026: True},
    }
    simulation = singles(
        2026,
        {"ended": student, "continues": {**student, placement: {2027: True}}},
        ["LONDON", "LONDON"],
    )
    assert simulation.calculate(infant, 2027).tolist() == [False, False]
    assert simulation.calculate("universal_credit", 2027) == pytest.approx(
        [0, 12 * 443.21], abs=0.01
    )
    assert simulation.calculate("warm_home_discount", 2027).tolist() == [0, 150]


def test_childcare_startup_controls_both_schemes_for_two_children():
    flag = "tax_free_childcare_self_employment_start_up_period"
    people, units, homes = {}, {}, {}
    for name, repeat in (("ended", False), ("renewed", True)):
        people[name] = {
            "age": {2026: 35},
            "self_employment_income": {2026: 4_000},
            flag: {2026: True, 2027: repeat},
        }
        children = [name + suffix for suffix in ("a", "b")]
        for child in children:
            people[child] = {"age": {2027: 2}, "childcare_expenses": {2027: 10_000}}
        members = [name, *children]
        units[name] = {
            "members": members,
            "would_claim_uc": {2026: False},
            "would_claim_tfc": {2026: True},
            "would_claim_extended_childcare": {2026: True},
        }
        homes[name] = {"members": members, "region": {2026: "LONDON"}}
    simulation = Simulation(
        situation={"people": people, "benunits": units, "households": homes}
    )
    # Each parent contribution of £8,000 earns 25% under the 2014 Act.
    assert simulation.calculate(
        "tax_free_childcare", 2027, map_to="benunit"
    ).tolist() == [
        0,
        2 * 8_000 * 0.25,
    ]
    ended, renewed = simulation.calculate("extended_childcare_entitlement", 2027)
    assert ended == 0 < renewed


def test_loss_of_uc_ends_scottish_child_payment():
    people = {
        "parent": {
            **trader(2026, 1, {2026: True}),
            "private_pension_income": {2027: 12_000},
        },
        "child": {"age": {2027: 12}, "employment_income": {2027: 500}},
        "other": {"age": {2027: 23}},
    }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": ["parent", "child"],
                    "benunit_reported_capital": {2027: 16_000},
                    "would_claim_uc": {2026: True},
                },
                "separate": {"members": ["other"]},
            },
            "households": {
                "home": {
                    "members": list(people),
                    "region": {2026: "SCOTLAND"},
                    "rent": {2026: 6_000},
                },
            },
        }
    )
    assert simulation.calculate("universal_credit", 2027)[0] == 0
    assert simulation.calculate("scottish_child_payment", 2027)[1] == 0
