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


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize(
    "country, driver, other, expected",
    [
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
