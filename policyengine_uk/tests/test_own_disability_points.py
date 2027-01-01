"""SI 2013/377 and SSI 2022/54 regulations 5 and 6 assess each person."""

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
