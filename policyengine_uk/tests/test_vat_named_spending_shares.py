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
    # With zero standard spending, only the 178 reduced and 182
    # intermediate days remain (FA 2021 ss92–93).
    meals = named * 31.65 / 360 if share == 0 else named * 32.65 / 365
    check(sim, 2021, round(other + meals, 4))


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


@pytest.mark.parametrize(
    "year,share,expected",
    [
        (2021, None, 2898.5507),  # 1400 / .483
        (2021, 8 / 14, 1650.0000),  # 8000 × 20% + 1050 / 21
        (2026, None, 2874.2609),  # 1400 / .483 × .99162
        (2026, 8 / 14, 1650.0000),
    ],
)
def test_review_standalone_oil(year, share, expected):
    sim = home(
        year,
        food_and_non_alcoholic_beverages_consumption=6000,
        clothing_and_footwear_consumption=8000,
        liquid_fuel_consumption=1050,
        confirmed_off_grid_heating_bills=True,
        **({} if share is None else {"full_rate_vat_expenditure_rate": share}),
    )
    check(sim, year, expected)


@pytest.mark.parametrize(
    "year,inputs,before,after",
    [
        (
            2027,
            dict(
                food_and_non_alcoholic_beverages_consumption=19000,
                restaurants_and_hotels_consumption=1000,
                qualifying_hospitality_spending=1000,
                reduced_hospitality_spending=1000,
                full_rate_vat_expenditure_rate=0.4,
            ),
            1600.0000,  # 8000 × 20%
            1450.0000,  # 7000 × 20% + 1000 × 5%
        ),
        (
            2026,
            dict(
                food_and_non_alcoholic_beverages_consumption=5000,
                recreation_consumption=1200,
                qualifying_admissions_spending=960,
                full_rate_vat_expenditure_rate=0.16428,
            ),
            212.7812,  # 6200 × .16428 × 20% + 960 × 69/365 × 5%
            96.0031,  # subtract 960 × 296/365 × 15%
        ),
    ],
)
def test_review_extension(year, inputs, before, after):
    sim = home(
        year,
        reform={"gov.hmrc.vat.hospitality.reduced": {"2026-04-06.2100-12-31": True}},
        **inputs,
    )
    assert sim.calculate("baseline_vat", year)[0] == pytest.approx(before, abs=0.001)
    assert sim.calculate("vat", year)[0] == pytest.approx(after, abs=0.001)
    assert sim.calculate("vat_change", year)[0] == pytest.approx(
        after - before, abs=0.001
    )


def test_review_july_zoo():
    sim = home(
        2026,
        housing_water_and_electricity_consumption=5000,
        recreation_consumption=1000,
        qualifying_admissions_spending=1000,
        full_rate_vat_expenditure_rate=0,
    )
    check(sim, 2026, 50.0000)  # No standard spending, 1000 × 5%.


def test_review_intermediate_year():
    sim = home(
        2027,
        reform={
            "gov.hmrc.vat.hospitality.intermediate_rate": {
                "2027-04-06.2100-12-31": 0.125
            }
        },
        restaurants_and_hotels_consumption=1000,
        qualifying_hospitality_spending=1000,
        intermediate_hospitality_spending=900,
    )
    # The remaining £100 also bears 12.5%.
    assert sim.calculate("vat", 2027)[0] == pytest.approx(125.0000, abs=0.001)


def test_review_unnamed_purchases():
    sim = home(
        2021,
        clothing_and_footwear_consumption=500,
        miscellaneous_consumption=1200,
        recreation_consumption=100,
        qualifying_admissions_spending=100,
        reduced_hospitality_spending=100,
        full_rate_vat_expenditure_rate=500 / 1800,
    )
    # 500 × 20% + 100 × 5%. Unnamed child seats would add £60 in law.
    check(sim, 2021, 105.0000)


@pytest.mark.parametrize("extra", [-0.01, 0, 0.01])
def test_review_standard_limit(extra):
    sim = home(
        2026,
        recreation_consumption=365,
        qualifying_admissions_spending=365,
        housing_water_and_electricity_consumption=635,
        full_rate_vat_expenditure_rate=(296 + extra) / 1000,
    )
    # The first £296 can be standard-day tickets. Any excess is unnamed.
    expected = (296 + extra) * 0.2 + (69 - min(extra, 0)) * 0.05
    check(sim, 2026, round(expected, 4))


@pytest.mark.parametrize("extra", [-0.01, 0, 0.01])
def test_review_standalone_limit(extra):
    sim = home(
        2021,
        restaurants_and_hotels_consumption=1000 + extra,
        qualifying_hospitality_spending=1000,
        reduced_hospitality_spending=1000,
        liquid_fuel_consumption=1050,
        confirmed_off_grid_heating_bills=True,
    )
    # Only a positive unnamed balance keeps the receipts estimate.
    expected = min(1000 + extra, 1000) * 0.05
    expected += extra * 0.1 / 0.483 if extra > 0 else 50
    check(sim, 2021, round(expected, 4))


def test_review_mixed_standalone_estimate():
    sim = home(
        2026,
        food_and_non_alcoholic_beverages_consumption=96,
        clothing_and_footwear_consumption=1796,
        recreation_consumption=1300,
        qualifying_admissions_spending=1300,
        liquid_fuel_consumption=1141,
        confirmed_off_grid_heating_bills=True,
    )
    # VAT is 1796 × .2 + 1300 × 62.65/365 + 1141/21 = £636.6703.
    # Keep 3192 × .1 / .483 × .99162 when dropping the bill risks
    # a larger error than the original estimate.
    check(sim, 2026, 655.3315)


@pytest.mark.parametrize("bill", [1574.99, 1575, 1575.01])
def test_review_mixed_estimate_limit(bill):
    sim = home(
        2021,
        clothing_and_footwear_consumption=1000,
        restaurants_and_hotels_consumption=1000,
        qualifying_hospitality_spending=1000,
        reduced_hospitality_spending=1000,
        liquid_fuel_consumption=bill,
        confirmed_off_grid_heating_bills=True,
    )
    # Half of £150 relief covers £1575 / 21. Above that, retain
    # 200 / .483 instead of 100 / .483 + 50.
    check(sim, 2021, 257.0393 if bill <= 1575 else 414.0787)
