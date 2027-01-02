"""SI 2013/377 and SR 2016/217 regulations 5 and 6 and SSI 2022/54 regulations
8 and 9 assess each person."""

import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND"])
@pytest.mark.parametrize(
    "component,scottish,standard,enhanced",
    [
        ("dl", "adp_daily_living", 3988.4000, 5959.2000),
        ("m", "adp_mobility", 1575.6000, 4160.0000),
    ],
)
def test_own_points_beside_another_category(
    component, scottish, standard, enhanced, region, reverse
):
    # Weekly rates times 52. Points are whole numbers, with steps at 8 and 12.
    award = scottish if region == "SCOTLAND" else f"pip_{component}"
    category = f"{award}_category"
    points = f"pip_{component}_points"
    activity = (
        "pip_dl_communicating_verbally" if component == "dl" else "pip_m_moving_around"
    )
    cases = {
        "a": ({points: {"2026": 12}}, enhanced),
        "b": ({category: {"2026": "STANDARD"}}, standard),
        "missing": ({}, 0.0000),
        "defaults": ({points: {"2026": -1}, activity: {"2026": "NOT_GIVEN"}}, 0.0000),
        "ended": ({points: {"2025": 12, "2026": 0}}, 0.0000),
        "none": ({points: {"2026": 12}, category: {"2026": "NONE"}}, 0.0000),
        "descriptor": ({activity: {"2026": "E"}, category: {"2026": "NONE"}}, enhanced),
        "conflict": ({activity: {"2026": "E"}, points: {"2026": 7}}, 0.0000),
        "earlier": ({points: {"2025": 12}}, enhanced),
        "carried": ({category: {"2025": "ENHANCED"}}, enhanced),
    }
    for score in (0, 7, 8, 9, 11, 12, 13):
        expected = enhanced if score >= 12 else standard if score >= 8 else 0.0000
        cases[f"score{score}"] = ({points: {"2026": score}}, expected)
    names = list(reversed(cases)) if reverse else list(cases)
    simulation = Simulation(
        situation={
            "people": {n: {"age": {"2025": 40}, **cases[n][0]} for n in names},
            "benunits": {n: {"members": [n]} for n in names},
            "households": {
                "home": {"members": ["a", "b"], "region": {"2025": region}},
                "other": {
                    "members": [n for n in names if n not in ("a", "b")],
                    "region": {"2025": region},
                },
            },
        }
    )
    amounts = simulation.calculate(award, 2026)
    for i, name in enumerate(names):
        assert amounts[i] == pytest.approx(cases[name][1], abs=0.001), name
    # For the projection compare against the same person's rate with no new entry.
    later = simulation.calculate(award, 2027)
    assert later[names.index("a")] == later[names.index("carried")] > 0
    assert later[names.index("none")] == 0.0000


COMPONENTS = {
    # Regulation 34 from April 2026: £76.70, £114.60, £30.30 and £80.00 x 52.
    "dl": ("daily_living", {"none": 0, "standard": 3988.4000, "enhanced": 5959.2000}),
    "m": ("mobility", {"none": 0, "standard": 1575.6000, "enhanced": 4160.0000}),
}


def awards(component, entered, partner=None, region="SCOTLAND"):
    """The PIP and ADP component in 2026-27 of a person and any partner."""
    names = {
        "category": f"adp_{COMPONENTS[component][0]}_category",
        "points": f"pip_{component}_points",
        "activities": f"pip_{component}_activity_points",
        "pip": f"pip_{component}_category",
    }
    people = {"person": {"age": {2026: 40}, **entered}}
    if partner is not None:
        people["partner"] = {"age": {2026: 42}, **partner}
    members = {"members": list(people)}
    regions = region if isinstance(region, dict) else {2024: region}
    simulation = Simulation(
        situation={
            "people": {
                who: {names.get(key, key): by_year for key, by_year in facts.items()}
                for who, facts in people.items()
            },
            "benunits": {"family": members},
            "households": {"home": {**members, "region": regions}},
        }
    )
    return [
        simulation.calculate(name, 2026).tolist()
        for name in (f"pip_{component}", f"adp_{COMPONENTS[component][0]}")
    ]


@pytest.mark.parametrize("partner", [None, {}, {2025: "ENHANCED"}, {2026: "ENHANCED"}])
@pytest.mark.parametrize("component", COMPONENTS)
@pytest.mark.parametrize(
    "level, entered",
    [
        # SSI 2022/54 regulations 47 and 48: a new determination sets the award.
        ("none", {"category": {2025: "ENHANCED"}, "points": {2026: 0}}),
        ("none", {"category": {2025: "ENHANCED"}, "points": {2026: 7}}),
        ("standard", {"category": {2025: "ENHANCED"}, "points": {2026: 8}}),
        ("standard", {"category": {2025: "ENHANCED"}, "points": {2026: 11}}),
        ("enhanced", {"category": {2025: "STANDARD"}, "points": {2026: 12}}),
        ("enhanced", {"category": {2025: "NONE"}, "points": {2026: 12}}),
        ("standard", {"category": {2024: "ENHANCED"}, "points": {2025: 8}}),
        (
            "none",
            {"category": {2025: "ENHANCED", 2027: "STANDARD"}, "points": {2026: 0}},
        ),
        # A category for the same year or a later one comes before the points.
        ("enhanced", {"category": {2026: "ENHANCED"}, "points": {2026: 0}}),
        ("none", {"category": {2026: "NONE"}, "points": {2026: 12}}),
        ("enhanced", {"category": {2025: "ENHANCED"}, "points": {2025: 0}}),
        ("enhanced", {"category": {2025: "ENHANCED"}, "points": {2024: 0}}),
        (
            "standard",
            {"category": {2024: "ENHANCED", 2026: "STANDARD"}, "points": {2025: 0}},
        ),
        # Without new points the award goes on. -1 is the default.
        ("enhanced", {"category": {2025: "ENHANCED"}}),
        ("enhanced", {"category": {2025: "ENHANCED"}, "points": {2026: -1}}),
        ("standard", {"category": {2025: "ENHANCED"}, "activities": {2026: 8}}),
        # A PIP category counts only beside points for the same year.
        ("enhanced", {"category": {2025: "ENHANCED"}, "pip": {2026: "STANDARD"}}),
        (
            "standard",
            {
                "category": {2025: "ENHANCED"},
                "points": {2026: 0},
                "pip": {2026: "STANDARD"},
            },
        ),
        (
            "enhanced",
            {
                "category": {2025: "STANDARD"},
                "points": {2026: 12},
                "pip": {2026: "NONE"},
            },
        ),
    ],
)
def test_scottish_category_and_points(level, entered, component, partner):
    amounts = COMPONENTS[component][1]
    expected = [amounts[level]]
    if partner is not None:
        expected.append(amounts["enhanced"] if partner else 0)
        partner = {"category": partner} if partner else {}
    pip, adp = awards(component, entered, partner)
    assert adp == pytest.approx(expected, abs=0.001)
    assert not any(pip)


@pytest.mark.parametrize(
    "component, level, facts",
    [
        # Regulation 22: no first claim from pension age on. The points are for
        # 2025, 12 months before the year of the award.
        ("dl", "enhanced", {"months_since_state_pension_age": {2026: 11}}),
        ("dl", "none", {"months_since_state_pension_age": {2026: 12}}),
        ("m", "enhanced", {"months_since_state_pension_age": {2026: 11}}),
        ("m", "none", {"months_since_state_pension_age": {2026: 12}}),
        # Regulation 25(3)(a) keeps mobility at the standard rate.
        ("dl", "enhanced", {"age": {2026: 72}, "category": {2024: "STANDARD"}}),
        ("m", "standard", {"age": {2026: 72}, "category": {2024: "STANDARD"}}),
    ],
)
def test_scottish_points_after_pension_age(component, level, facts):
    entered = {"age": {2026: 67}, "category": {2024: "NONE"}, "points": {2025: 12}}
    _, adp = awards(component, entered | facts)
    assert adp == pytest.approx([COMPONENTS[component][1][level]], abs=0.001)


@pytest.mark.parametrize("component", COMPONENTS)
@pytest.mark.parametrize(
    "region, entered, scottish",
    [
        (
            {2025: "SCOTLAND", 2026: "LONDON"},
            {"category": {2025: "ENHANCED"}, "points": {2026: 8}},
            False,
        ),
        (
            {2025: "LONDON", 2026: "SCOTLAND"},
            {"pip": {2025: "ENHANCED"}, "points": {2026: 8}},
            True,
        ),
        (
            {2024: "SCOTLAND", 2025: "LONDON", 2026: "SCOTLAND"},
            {"category": {2024: "ENHANCED"}, "points": {2025: 8}},
            True,
        ),
    ],
)
def test_newer_points_after_a_move(region, entered, scottish, component):
    standard = COMPONENTS[component][1]["standard"]
    expected = [0, standard] if scottish else [standard, 0]
    pip, adp = awards(component, entered, region=region)
    assert pip + adp == pytest.approx(expected, abs=0.001)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize(
    "country, driver, other, expected",
    [
        # Newer points lower a Scottish award from enhanced to standard. An
        # unanswered car keeps the £375 of Schedule 1 para 1, and the answer
        # YES halves it (para 1ZA).
        (
            "SCOTLAND",
            {"adp_mobility_category": {2025: "ENHANCED"}, "pip_m_points": {2026: 8}},
            {},
            375.0000,
        ),
        (
            "SCOTLAND",
            {"adp_mobility_category": {2025: "ENHANCED"}, "pip_m_points": {2026: 8}},
            {"adp_mobility_category": {2026: "NONE"}},
            375.0000,
        ),
        (
            "SCOTLAND",
            {
                "adp_mobility_category": {2025: "ENHANCED"},
                "pip_m_points": {2026: 8},
                "car_ved_reduction": "YES",
            },
            {},
            187.5000,
        ),
        # Regulation 25(3)(a) already held this award at the standard rate, with
        # the £200 of an unanswered car.
        (
            "SCOTLAND",
            {
                "age": 72,
                "adp_mobility_category": {2024: "ENHANCED"},
                "pip_m_points": {2025: 8, 2026: 11},
            },
            {},
            200.0000,
        ),
        # Enhanced mobility has no half rate.
        (
            "SCOTLAND",
            {"adp_mobility_category": {2025: "STANDARD"}, "pip_m_points": {2026: 12}},
            {},
            375.0000,
        ),
        # An entered NONE ends the Scottish award. Schedule 1 para 1: £375.
        (
            "SCOTLAND",
            {"pip_m_points": {2022: 8}, "adp_mobility_category": {2023: "NONE"}},
            {"pip_m_category": {2022: "NONE"}},
            375.0000,
        ),
        # Earlier points keep the calculation for an unanswered car beside
        # somebody else's category for the year of the charge.
        (
            "ENGLAND",
            {"pip_m_points": {2025: 8}},
            {"pip_m_category": {2026: "NONE"}},
            200.0000,
        ),
        # So does an entered mobility amount.
        (
            "ENGLAND",
            {"pip_m_points": {2024: 8}, "pip_m": {2026: 1575.60}},
            {"pip_m_category": {2025: "NONE"}},
            200.0000,
        ),
    ],
)
def test_older_points_and_an_unanswered_car(country, driver, other, expected):
    from policyengine_uk.tests.test_car_ved_reduction import NO_CATEGORY, duty

    people = {"driver": NO_CATEGORY | driver, "other": {"age": 42, **other}}
    assert duty(2026, people, country) == pytest.approx([expected, 0.0000], abs=0.001)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize(
    "country", ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
)
@pytest.mark.parametrize("theirs", ["STANDARD", "ENHANCED"])
def test_driver_mobility_beside_another_category(country, theirs):
    from policyengine_uk.tests.test_car_ved_reduction import NO_CATEGORY, duty

    category = "adp_mobility_category" if country == "SCOTLAND" else "pip_m_category"
    other = {"age": 42, category: theirs}
    # Schedule 1 para 1 charges £375 above 1,549 cc without a certificate.
    # With a current standard award in the home and no car-use answer,
    # the existing calculation keeps the £200 ordinary renewal rate.
    for score in (7, 8, 11, 12):
        driver = NO_CATEGORY | {"pip_m_points": score}
        expected = 200.0000 if theirs == "STANDARD" or 8 <= score <= 11 else 375.0000
        assert duty(2026, {"driver": driver, "other": other}, country) == [
            expected,
            0.0000,
        ]
    # The driver's own enhanced category takes precedence over eight points.
    driver = NO_CATEGORY | {"pip_m_points": 8, category: "ENHANCED"}
    expected = 200.0000 if theirs == "STANDARD" else 375.0000
    assert duty(2026, {"driver": driver, "other": other}, country) == [
        expected,
        0.0000,
    ]
