"""One household's disability benefit category leaves other households' alone.

Weekly rates for 2026-27: Personal Independence Payment and Adult Disability
Payment daily living £114.60 enhanced and £76.70 standard, mobility £80.00 and
£30.30; Child Disability Payment care £114.60, £76.70 and £30.30, mobility
£80.00 and £30.30. A year is 52 weeks.
"""

import pytest

from policyengine_uk import Simulation

ENHANCED_DAILY_LIVING = 114.60 * 52
ENHANCED_MOBILITY = 80.00 * 52
LOWER = 30.30 * 52


def simulate(year, *homes, region="SCOTLAND", **options):
    """Each home is a list of its people's inputs; each value is for the
    simulated year unless it is a dictionary of years."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for number, home in enumerate(homes):
        members = []
        for index, inputs in enumerate(home):
            name = f"person_{number}_{index}"
            members.append(name)
            situation["people"][name] = {
                key: value if isinstance(value, dict) else {year: value}
                for key, value in inputs.items()
            }
        situation["benunits"][f"family_{number}"] = {"members": members}
        situation["households"][f"home_{number}"] = {
            "members": members,
            "region": {year: region},
        }
    return Simulation(situation=situation, **options)


def adult(**inputs):
    return {"age": 40, **inputs}


def child(**inputs):
    return {"age": 8, **inputs}


CASES = [
    # name, first home, second home's input, output, first home's amount
    (
        [adult(pip_dl_category="ENHANCED")],
        adult(adp_daily_living_category="NONE"),
        "adp_daily_living",
        ENHANCED_DAILY_LIVING,
    ),
    (
        [adult(pip_m_points=12)],
        adult(adp_mobility_category="STANDARD"),
        "adp_mobility",
        ENHANCED_MOBILITY,
    ),
    (
        [adult(pip_dl_points=12)],
        adult(pip_dl_category="STANDARD"),
        "adp_daily_living",
        ENHANCED_DAILY_LIVING,
    ),
    (
        [child(dla_sc_category="HIGHER"), adult()],
        child(cdp_care_category="LOWER"),
        "cdp_care",
        ENHANCED_DAILY_LIVING,
    ),
    (
        [child(dla_m_category="LOWER"), adult()],
        child(cdp_mobility_category="HIGHER"),
        "cdp_mobility",
        LOWER,
    ),
]


@pytest.mark.parametrize("home, other, output, amount", CASES)
@pytest.mark.parametrize("other_year", [2025, 2026])
def test_scottish_payment_keeps_the_households_own_evidence(
    home, other, output, amount, other_year
):
    dated = {
        name: value if name == "age" else {other_year: value}
        for name, value in other.items()
    }
    simulation = simulate(2026, home, [dated, adult()])
    assert simulation.calculate(output, 2026)[0] == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize("region", ["NORTH_EAST", "WALES", "NORTHERN_IRELAND"])
def test_pip_category_carried_from_an_earlier_year(region):
    # The first person's award is from 2024; the neighbour's from 2025.
    simulation = simulate(
        2026,
        [adult(pip_dl_category={2024: "ENHANCED"})],
        [adult(pip_dl_category={2025: "STANDARD"})],
        region=region,
    )
    assert simulation.calculate("pip_dl_category", 2026).tolist() == [
        "ENHANCED",
        "STANDARD",
    ]
    assert simulation.calculate("pip", 2026).tolist() == pytest.approx(
        [ENHANCED_DAILY_LIVING, 76.70 * 52], abs=0.01
    )


def test_someone_left_out_in_the_same_household_has_no_category():
    # As when that household is simulated alone.
    home = [
        adult(pip_dl_category={2024: "ENHANCED"}),
        adult(pip_dl_category="STANDARD"),
    ]
    for others in ([], [[adult()]]):
        simulation = simulate(2026, home, *others)
        assert simulation.calculate("pip_dl_category", 2026)[:2].tolist() == [
            "NONE",
            "STANDARD",
        ]


@pytest.mark.parametrize(
    "points, category",
    [(7, "NONE"), (8, "STANDARD"), (11, "STANDARD"), (12, "ENHANCED"), (0, "NONE")],
)
def test_points_at_the_limits_beside_a_newer_category(points, category):
    simulation = simulate(
        2026,
        [adult(pip_dl_category={2024: "ENHANCED"}, pip_dl_points={2025: points})],
        [adult(pip_dl_category={2025: "ENHANCED"})],
    )
    assert simulation.calculate("pip_dl_category", 2026).tolist() == [
        category,
        "ENHANCED",
    ]


@pytest.mark.parametrize("year", [2015, 2019, 2022, 2023, 2026])
def test_first_home_matches_itself_alone(year):
    home = [
        adult(pip_dl_category="ENHANCED", pip_m_points=8),
        child(dla_sc_category="MIDDLE", dla_m_category="LOWER"),
    ]
    other = [
        adult(
            adp_daily_living_category="STANDARD",
            adp_mobility_category="NONE",
            pip_m_category="ENHANCED",
        ),
        child(cdp_care_category="NONE", cdp_mobility_category="LOWER"),
    ]
    alone, beside = simulate(year, home), simulate(year, home, other)
    for name in ("adult_disability_payment", "child_disability_payment", "pip", "dla"):
        assert beside.calculate(name, year)[:2].tolist() == pytest.approx(
            alone.calculate(name, year).tolist(), abs=0.01
        )


def test_a_reformed_rate_reaches_the_first_home():
    reform = {
        "gov.social_security_scotland.adult_disability_payment.mobility.enhanced": {
            "2026-01-01.2026-12-31": 100
        }
    }
    simulation = simulate(
        2026,
        [adult(pip_m_points=12)],
        [adult(adp_mobility_category="NONE")],
        reform=reform,
    )
    assert simulation.calculate("adp_mobility", 2026).tolist() == pytest.approx(
        [100 * 52, 0], abs=0.01
    )
