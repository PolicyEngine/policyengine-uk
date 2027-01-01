"""UC reg 24(2) and NI reg 25(2) require an entitlement in each period."""

import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.tests.test_uc_part_year import additions

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

COMPONENTS = (
    "dla_sc",
    "dla_m",
    "pip_dl",
    "pip_m",
    "cdp_care",
    "cdp_mobility",
    "adp_daily_living",
    "adp_mobility",
)


@pytest.mark.parametrize("flag", [True, False])
@pytest.mark.parametrize(
    "region, care, mobility, top, low",
    [
        ("LONDON", "dla_sc", "dla_m", "HIGHER", "LOWER"),
        ("NORTHERN_IRELAND", "dla_sc", "dla_m", "HIGHER", "LOWER"),
        ("LONDON", "pip_dl", "pip_m", "ENHANCED", "STANDARD"),
        ("SCOTLAND", "cdp_care", "cdp_mobility", "HIGHER", "LOWER"),
        ("SCOTLAND", "adp_daily_living", "adp_mobility", "ENHANCED", "STANDARD"),
    ],
)
def test_award_duration(region, care, mobility, top, low, flag):
    child = {"is_disabled_for_benefits": flag, "is_blind": False}
    if region == "SCOTLAND":
        child.update(age=16, current_education="UPPER_SECONDARY")
        child[f"has_transferred_to_{care[:3]}"] = True
    quarter = {care: 1489.80, care + "_category": top}
    full_mobility = {mobility: 1575.60, mobility + "_category": low}
    standard = "MIDDLE" if top == "HIGHER" else "STANDARD"
    # 13, 26 and 52 weeks represent 3, 6 and 12 assessment periods.
    for facts, lower, higher in [
        (quarter, 0.0000, 1544.1300),
        (dict.fromkeys(COMPONENTS, 0) | quarter, 0.0000, 1544.1300),
        (quarter | {care: 2979.60}, 0.0000, 3088.2600),
        (quarter | {care: 5959.20}, 0.0000, 6176.5200),
        (quarter | full_mobility, 1483.1100, 1544.1300),
        ({care: 1994.20, care + "_category": standard}, 988.7400, 0.0000),
        (full_mobility | {mobility: 787.80}, 988.7400, 0.0000),
        (quarter | {"is_blind": True}, 0.0000, 6176.5200),
    ]:
        assert additions(child | facts, region) == pytest.approx(
            [lower, higher], abs=0.001
        ), facts


@pytest.mark.parametrize(
    "facts, lower",
    [
        ({}, 1977.4800),
        ({"dla_sc": 1000}, 1977.4800),
        ({"dla": 1000}, 1977.4800),
        ({"dla_sc_category": "HIGHER", "dla_sc": -0.01}, 1977.4800),
        ({"dla_sc_category": "HIGHER", "dla_sc": 0}, 1977.4800),
        ({"dla_sc_category": "HIGHER", "dla_sc": 0.01}, 0.0000),
    ],
)
def test_flag_fallback(facts, lower):
    # One penny of known highest care shows one period: £514.71.
    higher = 514.7100 if facts.get("dla_sc") == 0.01 else 0.0000
    assert additions({"is_disabled_for_benefits": True} | facts) == pytest.approx(
        [lower, higher], abs=0.001
    )


@pytest.mark.parametrize("flag", [True, False])
@pytest.mark.parametrize(
    "facts",
    [
        {"has_highest_cdp_care_award": True},
        {
            "has_enhanced_adp_daily_living_award": True,
            "age": 17,
            "current_education": "UPPER_SECONDARY",
        },
    ],
)
def test_scottish_award_entered_by_itself(facts, flag):
    # Reg 24(2)(b): £514.71 x 12, without a category or an amount.
    child = {"is_disabled_for_benefits": flag, **facts}
    assert additions(child, "SCOTLAND") == pytest.approx([0.0000, 6176.5200], abs=0.001)


@pytest.mark.parametrize(
    "category, amount, lower, higher",
    [
        # 52 x £30.30 = £1,575.60 in whole pounds.
        ("LOWER", 1575, 1977.4800, 0.0000),
        # 4 weeks at £110.40 and 48 at £114.60: a first payment in arrears.
        ("HIGHER", 5942.40, 0.0000, 6176.5200),
        # Half a period on either side: 11.5 x 496.60 = £5,710.90.
        ("HIGHER", 5710.80, 0.0000, 5661.8100),
        ("HIGHER", 5711.00, 0.0000, 6176.5200),
    ],
)
def test_whole_periods(category, amount, lower, higher):
    awards = {"dla_sc": amount, "dla_sc_category": category}
    assert additions(awards) == pytest.approx([lower, higher], abs=0.001)


@pytest.mark.parametrize(
    "region, care, category, amount, months",
    [
        # Eleven months at the highest rate, one at the rate entered:
        # 52 / 12 x (11 x £114.60 + £76.70), or + £30.30 for the lowest.
        ("LONDON", "dla_sc", "MIDDLE", 5794.97, 11),
        ("NORTHERN_IRELAND", "dla_sc", "MIDDLE", 5794.97, 11),
        ("LONDON", "dla_sc", "LOWER", 5593.90, 11),
        ("LONDON", "pip_dl", "STANDARD", 5794.97, 11),
        # Nine months and three.
        ("LONDON", "dla_sc", "MIDDLE", 5466.50, 9),
        # Less than the amount that shows the highest rate on its own.
        ("LONDON", "dla_sc", "MIDDLE", 4000, 0),
        ("LONDON", "dla_sc", "MIDDLE", 3988.40, 0),
    ],
)
def test_rate_that_fell_late_in_the_year(region, care, category, amount, months):
    child = {care: amount, care + "_category": category}
    if care == "pip_dl":
        child.update(age=16, current_education="UPPER_SECONDARY")
    # Reg 36: £514.71 for each month at the highest rate, £164.79 for the others.
    assert additions(child, region) == pytest.approx(
        [(12 - months) * 164.7900, months * 514.7100], abs=0.001
    )


@pytest.mark.parametrize("adult", [False, True])
@pytest.mark.parametrize("entered", [False, True])
def test_rate_that_fell_late_in_the_year_in_scotland(adult, entered):
    # The Scottish variables ask for an amount nearer to a full year at the top
    # rate: 51 weeks at £114.60 and one at £76.70, which round to twelve months.
    # Entering the award itself lets a lower amount split the months.
    amount, months = (5794.97, 11) if entered else (5921.30, 12)
    if adult:
        child = {
            "age": 16,
            "current_education": "UPPER_SECONDARY",
            "has_transferred_to_adp": True,
            "adp_daily_living": amount,
            "adp_daily_living_category": "STANDARD",
        }
        award = "has_enhanced_adp_daily_living_award"
    else:
        child = {"cdp_care": amount, "cdp_care_category": "MIDDLE"}
        award = "has_highest_cdp_care_award"
    if entered:
        child[award] = True
    assert additions(child, "SCOTLAND") == pytest.approx(
        [(12 - months) * 164.7900, months * 514.7100], abs=0.001
    )


def test_zero_rate_with_points():
    reform = Reform.from_dict(
        {"gov.dwp.pip.daily_living.enhanced": {"2026-01-01.2026-12-31": 0}},
        country_id="uk",
    )
    student = {"age": {2026: 16}, "current_education": {2026: "UPPER_SECONDARY"}}
    people = {
        "parent": {"age": {2026: 35}, "is_benunit_head": {2026: True}},
        "points": {**student, "pip_dl_points": {2026: 12}},
        "none": student,
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": list(people)}},
            "households": {"home": {"members": list(people)}},
        },
        reform=reform,
    )
    result = sim.calculate("uc_individual_severely_disabled_child_element", 2026)
    assert result.tolist() == pytest.approx([0.0000, 6176.5200, 0.0000], abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("zero_rate", [False, True])
def test_siblings(reverse, zero_rate):
    reform = None
    if zero_rate:
        reform = Reform.from_dict(
            {
                f"gov.dwp.dla.{part}.higher": {"2026-01-01.2026-12-31": 0}
                for part in ("self_care", "mobility")
            },
            country_id="uk",
        )
    children = {
        "care": {
            "age": {2026: 9},
            "dla_sc_category": {2026: "HIGHER"},
            "is_disabled_for_benefits": {2026: True},
        },
        "mobile": {"age": {2026: 8}, "dla_m_category": {2026: "LOWER"}},
    }
    if not zero_rate:
        children["care"]["dla_sc"] = {2026: 1489.80}
    if reverse:
        children = dict(reversed(children.items()))
    members = ["parent", *children]
    sim = Simulation(
        situation={
            "people": {
                "parent": {"age": {2026: 35}, "is_benunit_head": {2026: True}},
                **children,
                "other": {"age": {2026: 40}},
            },
            "benunits": {"a": {"members": members}, "b": {"members": ["other"]}},
            "households": {
                "a": {"members": members, "region": {2026: "NORTHERN_IRELAND"}},
                "b": {"members": ["other"]},
            },
        },
        reform=reform,
    )
    condition = sim.calculate("meets_uc_higher_disabled_child_condition", 2026)
    assert condition.tolist() == [False, not reverse, reverse, False]
    higher = 6176.5200 if zero_rate else 1544.1300
    assert sim.calculate("uc_disability_elements", 2026).tolist() == pytest.approx(
        [higher + 1977.4800, 0.0000], abs=0.001
    )


@pytest.mark.parametrize(
    "component, category, path",
    [
        ("dla_sc", "HIGHER", "dwp.dla.self_care.higher"),
        ("pip_dl", "ENHANCED", "dwp.pip.daily_living.enhanced"),
        (
            "cdp_care",
            "HIGHER",
            "social_security_scotland.child_disability_payment.care.higher",
        ),
        (
            "adp_daily_living",
            "ENHANCED",
            "social_security_scotland.adult_disability_payment.daily_living.enhanced",
        ),
    ],
)
def test_zero_weekly_rate(component, category, path):
    reform = Reform.from_dict(
        {"gov." + path: {"2026-01-01.2026-12-31": 0}}, country_id="uk"
    )
    people = {
        "parent": {"age": {2026: 35}, "is_benunit_head": {2026: True}},
        "entitled": {"age": {2026: 9}, component + "_category": {2026: category}},
        **{
            name: {"age": {2026: 8}, component: {2026: amount}}
            for name, amount in [("negative", -0.01), ("zero", 0), ("paid", 0.01)]
        },
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": list(people)}},
            "households": {
                "home": {"members": list(people), "region": {2026: "SCOTLAND"}}
            },
        },
        reform=reform,
    )
    # At zero weekly rate only positive cash can pass the amount-only proxy.
    result = sim.calculate("uc_individual_severely_disabled_child_element", 2026)
    assert result.tolist() == pytest.approx(
        [0.0000, 6176.5200, 0.0000, 0.0000, 6176.5200], abs=0.001
    )
