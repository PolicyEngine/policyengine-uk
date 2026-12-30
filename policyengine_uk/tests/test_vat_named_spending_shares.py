import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def home(year, reform=None, **inputs):
    return Simulation(
        reform=reform,
        situation={
            "people": {"adult": {"age": {year: 42}}},
            "households": {
                "home": {
                    "members": ["adult"],
                    "region": {year: "LONDON"},
                    **{name: {year: value} for name, value in inputs.items()},
                }
            },
        },
    )


def check(sim, year, expected):
    for name in ("vat", "baseline_vat"):
        assert sim.calculate(name, year)[0] == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("year", [2021, 2020])
def test_standard_stay_in_share(year):
    sim = home(
        year,
        restaurants_and_hotels_consumption=1000,
        housing_water_and_electricity_consumption=4000,
        qualifying_hospitality_spending=1000,
        reduced_hospitality_spending=0,
        intermediate_hospitality_spending=0,
        full_rate_vat_expenditure_rate=0.2,
    )
    check(sim, year, 200.0000)  # The stay accounts for all £1,000 at 20%.


@pytest.mark.parametrize("year", [2026, 2021])
def test_zoo_outside_share(year):
    sim = home(
        year,
        recreation_consumption=1200,
        qualifying_admissions_spending=960,
        reduced_hospitality_spending=960,
        intermediate_hospitality_spending=0,
        full_rate_vat_expenditure_rate=0.2,
    )
    check(sim, year, 96.0000)  # 960 × 5% + 240 × 20%


def test_childrens_meals_across_year():
    sim = home(
        2026,
        food_and_non_alcoholic_beverages_consumption=6000,
        housing_water_and_electricity_consumption=6000,
        clothing_and_footwear_consumption=6000,
        restaurants_and_hotels_consumption=2000,
        qualifying_hospitality_spending=2000,
        full_rate_vat_expenditure_rate=0.381096,
    )
    # £20,000 × .381096 × 20% + £2,000 × 69/365 × 5%
    check(sim, 2026, 1543.2881)


@pytest.mark.parametrize("share", [0, 0.2, 0.4, 0.5, 0.8, 1])
@pytest.mark.parametrize("named", [0, 600, 1200])
def test_share_and_even_meals(share, named):
    sim = home(
        2021,
        restaurants_and_hotels_consumption=1200,
        qualifying_hospitality_spending=named,
        full_rate_vat_expenditure_rate=share,
    )
    rest = 1200 - named
    if not named or share == 0.5:
        other = rest * share * 0.2 / 0.483
    else:
        other = min(rest, max(1200 * share - named * 5 / 365, 0)) * 0.2
    check(sim, 2021, round(other + named * 32.65 / 365, 4))


@pytest.mark.parametrize(
    "year,rent,share,expected",
    [
        (2021, 0, None, 50.0000),
        (2026, 0, None, 50.0000),
        (2021, 6000, None, 4190.7867),  # 20000 × .5 × .2 / .483 + 50
        (2021, 6000, 8000 / 21050, 1650.0000),  # 8000 × .2 + 1050 / 21
    ],
)
def test_oil_in_housing(year, rent, share, expected):
    sim = home(
        year,
        housing_water_and_electricity_consumption=rent + 1050,
        liquid_fuel_consumption=1050,
        confirmed_off_grid_heating_bills=True,
        food_and_non_alcoholic_beverages_consumption=rent,
        clothing_and_footwear_consumption=8000 if rent else 0,
        **({} if share is None else {"full_rate_vat_expenditure_rate": share}),
    )
    check(sim, year, expected)


@pytest.mark.parametrize("reported", [1000, 900])
def test_whole_year_at_five_percent(reported):
    sim = home(
        2027,
        reform={"gov.hmrc.vat.hospitality.reduced": {"2026-04-06.2100-12-31": True}},
        restaurants_and_hotels_consumption=1000,
        qualifying_hospitality_spending=1000,
        reduced_hospitality_spending=reported,
    )
    assert sim.calculate("vat", 2027)[0] == pytest.approx(50.0000, abs=0.001)


def test_independently_rounded_receipts():
    sim = home(
        2021,
        restaurants_and_hotels_consumption=200.13,
        qualifying_hospitality_spending=200.13,
        reduced_hospitality_spending=100.10,
        intermediate_hospitality_spending=100.04,
    )
    check(sim, 2021, 17.5100)  # 100.10 × 5% + 100.04 × 12.5%


@pytest.mark.parametrize(
    "total,named,reduced,intermediate,rent,expected",
    [
        (1200, 1200, 1200, 0, 0, 60.0000),  # £1,260 gross, enter both net
        (3650, 3650, -1, -1, 0, 326.5000),  # 10 × 32.65
        (3650, 3650, 0, 0, 0, 730.0000),  # April stay
        (3650, 3650, 3650, 0, 0, 182.5000),  # September stay
        (1000, 500, 500, 0, 0, 128.5197),  # 25 + 50 / .483
        (1000, 1000, 0, 0, 1000, 407.0393),  # 200 + 100 / .483
    ],
)
def test_receipts_and_stays(total, named, reduced, intermediate, rent, expected):
    sim = home(
        2021,
        restaurants_and_hotels_consumption=total,
        housing_water_and_electricity_consumption=rent,
        qualifying_hospitality_spending=named,
        reduced_hospitality_spending=reduced,
        intermediate_hospitality_spending=intermediate,
    )
    check(sim, 2021, expected)


@pytest.mark.parametrize("extra", [0.005, 0.015, 0.025])
def test_period_rounding_limit(extra):
    sim = home(
        2021,
        restaurants_and_hotels_consumption=200,
        qualifying_hospitality_spending=200,
        reduced_hospitality_spending=100,
        intermediate_hospitality_spending=100 + extra,
    )
    if extra > 0.015:
        with pytest.raises(ValueError, match="overlap"):
            sim.calculate("vat", 2021)
    else:
        check(sim, 2021, round(5 + (100 + extra) * 0.125, 4))


@pytest.mark.parametrize("bill", [1049.99, 1050, 1050.01])
def test_combined_bills_and_meals(bill):
    sim = home(
        2021,
        housing_water_and_electricity_consumption=1050,
        solid_fuel_consumption=bill,
        confirmed_off_grid_heating_bills=True,
        restaurants_and_hotels_consumption=1000,
        qualifying_hospitality_spending=1000,
        reduced_hospitality_spending=1000,
    )
    gross = min(bill, 1050)
    check(sim, 2021, round(50 + gross / 21 + (1050 - gross) * 0.1 / 0.483, 4))


@pytest.mark.parametrize(
    "name,phrase",
    [
        ("reduced_hospitality_spending", "15 July 2020 to 30 September 2021"),
        ("reduced_hospitality_spending", "25 June to 1 September 2026"),
        (
            "qualifying_hospitality_spending",
            "restaurants_and_hotels_consumption without VAT",
        ),
        ("qualifying_admissions_spending", "recreation_consumption without VAT"),
        ("full_rate_vat_expenditure_rate", "standard-rate days"),
    ],
)
def test_entry_instructions(name, phrase):
    from policyengine_uk.system import system

    assert phrase in system.variables[name].documentation
