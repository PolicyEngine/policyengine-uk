"""Car vehicle excise duty in every year from 2015-16 (#1874).

Amounts are read from Vehicle Excise and Registration Act 1994, Schedule 1, as
it applied to licences taken out in each year from 1 April. Finance Act 2016
s. 150 and Finance Act 2017 s. 20 backdate their rates to 1 April.
"""

from datetime import date, timedelta

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

YEARS = range(2015, 2027)
LIMITS = [100, 110, 120, 130, 140, 150, 165, 175, 185, 200, 225, 255]
MODERN_LIMITS = [0, 50, 75, 90, 100, 110, 130, 150, 170, 190, 225, 255]
# Paragraph 1B: any licence but the first. Rate above 100 g/km, by band.
GRADUATED = {
    2015: [0, 20, 30, 110, 130, 145, 180, 205, 225, 265, 290, 490, 505],
    2016: [0, 20, 30, 110, 130, 145, 185, 210, 230, 270, 295, 500, 515],
    2017: [0, 20, 30, 115, 135, 150, 190, 220, 240, 280, 305, 520, 535],
    2018: [0, 20, 30, 120, 140, 155, 195, 230, 250, 290, 315, 540, 555],
    2019: [0, 20, 30, 125, 145, 160, 200, 235, 260, 300, 325, 555, 570],
    2020: [0, 20, 30, 125, 150, 165, 205, 240, 265, 305, 330, 565, 580],
    2021: [0, 20, 30, 130, 155, 170, 210, 250, 275, 315, 340, 585, 600],
    2022: [0, 20, 30, 135, 165, 180, 220, 265, 290, 330, 360, 615, 630],
    2023: [0, 20, 35, 150, 180, 200, 240, 290, 320, 365, 395, 675, 695],
    2024: [0, 20, 35, 160, 190, 210, 255, 305, 335, 385, 415, 710, 735],
    2025: [20, 20, 35, 165, 195, 215, 265, 315, 345, 395, 430, 735, 760],
    2026: [20, 20, 35, 170, 200, 225, 275, 325, 360, 410, 445, 760, 790],
}
# Paragraph 1B, Table 1: first licence before the April 2017 change.
GRADUATED_FIRST = {
    2015: [0, 0, 0, 0, 130, 145, 180, 295, 350, 490, 640, 870, 1100],
    2016: [0, 0, 0, 0, 130, 145, 185, 300, 355, 500, 650, 885, 1120],
}
# Paragraph 1GC, Table 1: first licence for cars registered from April 2017.
MODERN_FIRST = {
    2017: [0, 10, 25, 100, 120, 140, 160, 200, 500, 800, 1200, 1700, 2000],
    2018: [0, 10, 25, 105, 125, 145, 165, 205, 515, 830, 1240, 1760, 2070],
    2019: [0, 10, 25, 110, 130, 150, 170, 210, 530, 855, 1280, 1815, 2135],
    2020: [0, 10, 25, 110, 135, 155, 175, 215, 540, 870, 1305, 1850, 2175],
    2021: [0, 10, 25, 115, 140, 160, 180, 220, 555, 895, 1345, 1910, 2245],
    2022: [0, 10, 25, 120, 150, 170, 190, 230, 585, 945, 1420, 2015, 2365],
    2023: [0, 10, 30, 130, 165, 185, 210, 255, 645, 1040, 1565, 2220, 2605],
    2024: [0, 10, 30, 135, 175, 195, 220, 270, 680, 1095, 1650, 2340, 2745],
    2025: [10, 110, 130, 270, 350, 390, 440, 540, 1360, 2190, 3300, 4680, 5490],
    2026: [10, 115, 135, 280, 365, 405, 455, 560, 1410, 2270, 3420, 4850, 5690],
}
# Over 1,549 cc, and not over (paragraph 1); standard and higher rate
# (paragraphs 1GD and 1GE(2)); higher rate at 0 g/km (paragraph 1GE(4)).
FLAT = {
    2015: (230, 145, None, None, None),
    2016: (235, 145, None, None, None),
    2017: (245, 150, 140, 450, 310),
    2018: (255, 155, 140, 450, 310),
    2019: (265, 160, 145, 450, 320),
    2020: (270, 165, 150, 475, 0),
    2021: (280, 170, 155, 490, 0),
    2022: (295, 180, 165, 520, 0),
    2023: (325, 200, 180, 570, 0),
    2024: (345, 210, 190, 600, 0),
    2025: (360, 220, 195, 620, 195),
    2026: (375, 230, 200, 640, 200),
}


def cars(year, rows, scenario=None):
    """Duty on each car, one adult and one household for each."""
    names = [f"p{i}" for i in range(len(rows))]
    people = {
        name: {"age": {year: 40}, **{k: {year: v} for k, v in row.items()}}
        for name, row in zip(names, rows)
    }
    groups = {name: {"members": [name]} for name in names}
    simulation = Simulation(
        situation={"people": people, "benunits": groups, "households": groups},
        scenario=scenario,
    )
    return simulation.calculate("vehicle_excise_duty", year).tolist()


def car(registered, co2=0, fuel="PETROL", price=0, engine=0):
    return {
        "car_first_registration_date": registered,
        "car_co2_emissions": co2,
        "car_fuel_type": fuel,
        "car_list_price": price,
        "car_engine_size": engine,
    }


def band(limits, rates, co2):
    """The rate for the first band whose upper limit the figure is within."""
    return next((rate for limit, rate in zip(limits, rates) if co2 <= limit), rates[-1])


@pytest.mark.parametrize("year", YEARS)
def test_later_licence_bands_at_and_above_each_limit(year):
    figures = [g for limit in LIMITS for g in (limit, limit + 1)]
    expected = [band(LIMITS, GRADUATED[year], g) for g in figures]
    assert cars(year, [car("2010-05-01", g) for g in figures]) == expected


@pytest.mark.parametrize("year", [2015, 2016])
def test_first_licence_before_april_2017(year):
    figures = [g for limit in LIMITS for g in (limit, limit + 1)]
    expected = [band(LIMITS, GRADUATED_FIRST[year], g) for g in figures]
    rows = [car(f"{year}-05-01", g) for g in figures]
    assert cars(year, rows) == expected
    # Registered in the last quarter of the rate year: still a first licence.
    assert cars(year, [car(f"{year + 1}-03-31", 260)]) == [GRADUATED_FIRST[year][-1]]


@pytest.mark.parametrize("year", range(2017, 2027))
def test_first_licence_from_april_2017(year):
    figures = [g for limit in MODERN_LIMITS for g in (limit, limit + 1)]
    expected = [band(MODERN_LIMITS, MODERN_FIRST[year], g) for g in figures]
    assert cars(year, [car(f"{year}-05-01", g) for g in figures]) == expected


@pytest.mark.parametrize("year", range(2017, 2027))
def test_diesel_pays_one_band_up_on_a_first_licence_from_april_2018(year):
    """Finance Act 2018 s. 44 added Table 2 for licences from 1 April 2018."""
    figures = [50, 75, 90, 100, 110, 130, 150, 170, 190, 225, 255, 256]
    ordinary = MODERN_FIRST[year][1:]
    expected = ordinary if year == 2017 else [*ordinary[1:], ordinary[-1]]
    first = [car(f"{year}-05-01", g, "DIESEL_NON_RDE2") for g in figures]
    assert cars(year, first) == expected
    if year > 2017:
        # The next licence is at the standard rate, as for any other car.
        later = [car("2017-05-01", 130, "DIESEL_NON_RDE2")]
        assert cars(year, later) == [FLAT[year][2]]


@pytest.mark.parametrize("year", YEARS)
def test_flat_rates(year):
    over, under, standard, higher, electric = FLAT[year]
    rows = [car("2000-05-01", engine=1_549), car("2000-05-01", engine=1_550)]
    expected = [under, over]
    if year >= 2018:
        rows += [
            car("2017-04-01", 150, price=40_000),
            car(f"{year - 1}-05-01", 150, price=40_001),
            car("2017-05-01", 0, "ELECTRIC", price=40_000),
            car("2018-05-01" if year > 2018 else "2017-05-01", 0, "ELECTRIC", 40_001),
        ]
        expected += [
            standard,
            higher,
            0 if year < 2025 else standard,
            electric,
        ]
    assert cars(year, rows) == expected


def test_which_cars_stay_on_the_older_bands():
    """31 March 2017 keeps the CO2 band for life; 1 April 2017 pays flat."""
    rows = [car("2017-03-31", 105), car("2017-04-01", 105), car("2001-02-28", 105)]
    assert cars(2018, rows) == [20, 140, 155]
    assert cars(2023, rows) == [20, 180, 200]
    # Before 23 March 2006 no more than the band ending at 225 g/km.
    rows = [car("2001-03-01", 300), car("2006-03-22", 300), car("2006-03-23", 300)]
    assert cars(2015, rows) == [290, 290, 505]
    assert cars(2022, rows) == [360, 360, 630]


def test_higher_rate_lasts_five_licences():
    """A petrol car at £45,000 registered on 1 May 2017."""
    petrol = car("2017-05-01", 140, price=45_000)
    electric = car("2017-05-01", 0, "ELECTRIC", price=45_000)
    duty = {year: cars(year, [petrol, electric]) for year in range(2016, 2025)}
    assert duty == {
        2016: [0, 0],
        2017: [200, 0],
        2018: [450, 310],
        2019: [450, 320],
        2020: [475, 0],
        2021: [490, 0],
        2022: [520, 0],
        2023: [180, 0],
        2024: [190, 0],
    }


def test_alternative_fuel_pays_ten_pounds_less():
    fuel = "ALTERNATIVE_FUEL"
    rows = [car("2010-05-01", 105, fuel), car("2010-05-01", 100, fuel)]
    assert cars(2015, [*rows, car("2015-05-01", 135, fuel)]) == [10, 0, 120]
    rows = [
        car("2017-05-01", 50, fuel),
        car("2017-05-01", 130, fuel, 50_000),
        car("2018-05-01", 50, fuel),
        car("2018-05-01", 51, fuel),
    ]
    assert cars(2018, rows) == [130, 440, 0, 15]


def test_a_diesel_at_zero_takes_the_first_row_of_its_table_from_2025():
    """Table 2 begins "equal to or exceeding 0", so it has no £10 row."""
    row = [car("2025-05-01", 0, "DIESEL_NON_RDE2")]
    assert cars(2025, row) == [130]
    assert cars(2026, [car("2026-05-01", 0, "DIESEL_NON_RDE2")]) == [135]
    assert cars(2027, [car("2027-05-01", 0, "DIESEL_NON_RDE2")]) == [140]


def test_couple_and_second_family_each_pay_for_their_own_car():
    year = 2019
    people = {
        "head": {**car("2010-05-01", 145), "age": 45},
        "partner": {**car("2017-06-01", 0, "ELECTRIC", 60_000), "age": 45},
        "child": {"age": 10},
        "lodger": {**car("2000-01-01", engine=1_200), "age": 30},
    }
    situation = {
        "people": {
            name: {k: {year: v} for k, v in values.items()}
            for name, values in people.items()
        },
        "benunits": {
            "family": {"members": ["head", "partner", "child"]},
            "second": {"members": ["lodger"]},
        },
        "households": {"home": {"members": list(people)}},
    }
    for region in ("LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"):
        situation["households"]["home"]["region"] = {year: region}
        simulation = Simulation(situation=situation)
        by_person = simulation.calculate("car_vehicle_excise_duty", year).tolist()
        assert by_person == [160, 320, 0, 160]
        assert simulation.calculate("vehicle_excise_duty", year).tolist() == [640]


@pytest.mark.parametrize(
    "year, cutoff, rate",
    [
        (2015, 1975, 230),
        (2016, 1976, 235),
        (2017, 1977, 245),
        (2023, 1983, 325),
        (2026, 1986, 375),
        (2030, 1990, 390),
    ],
)
def test_historic_car_registration(year, cutoff, rate):
    # Schedule 2 paragraph 1A requires construction strictly before 1 January.
    boundary = date(cutoff, 1, 1)
    rows = [
        car((boundary + timedelta(days=offset)).isoformat(), engine=2000)
        for offset in (-1, 0, 1)
    ]
    built_earlier = {**rows[2], "car_is_ved_exempt": True}
    rows.extend([built_earlier, car("1960-01-01", engine=2000), {}])
    assert cars(year, rows) == [0, rate, rate, 0, 0, 0]


def test_exemption_and_emissions_inputs_in_2023():
    new = car("2023-06-01", 256)
    renewal = car("2022-06-01", 45, "ALTERNATIVE_FUEL", 60_000)
    missing = {k: v for k, v in renewal.items() if k != "car_co2_emissions"}
    rows = [
        new,
        {**new, "car_is_ved_exempt": True},
        renewal,
        {**renewal, "car_is_qualifying_taxi": True},
        missing,
        {**missing, "car_co2_emissions": 0},
    ]
    assert cars(2023, rows) == [2605, 0, 560, 170, 560, 0]


def test_an_exempt_car_and_no_car_pay_nothing():
    exempt = {**car("2010-05-01", 260), "car_is_ved_exempt": True}
    for year in (2015, 2019, 2023):
        assert cars(year, [exempt, {}]) == [0, 0]


def test_reform_of_an_earlier_year():
    scenario = Scenario(
        parameter_changes={
            "gov.dft.vehicle_excise_duty.zero_emission_expensive_car_rate": {
                "2018": 100
            },
            "gov.dft.vehicle_excise_duty.graduated_first_year[4].amount": {"2016": 1},
        }
    )
    electric = [car("2017-05-01", 0, "ELECTRIC", 50_000)]
    assert cars(2018, electric, scenario) == [100]
    assert cars(2019, electric, scenario) == [320]
    # 165 g/km is within the fourth band (index 3), 166 in the changed one.
    first = [car("2016-05-01", 165), car("2016-05-01", 166)]
    assert cars(2016, first, scenario) == [185, 1]


def test_ending_the_exemption_keeps_the_rate_for_expensive_electric_cars():
    """Paragraph 1GE(4) set £310 in its own right; others would pay £140."""
    scenario = Scenario(
        parameter_changes={
            "gov.dft.vehicle_excise_duty.zero_emission_exempt": {"2018": False}
        }
    )
    rows = [car("2017-06-01", 0, "ELECTRIC", price) for price in (45_000, 30_000)]
    assert cars(2018, rows, scenario) == [310, 140]


def test_delaying_the_april_2017_change_does_not_revive_the_old_first_table():
    """Paragraph 1B has had one table since 1 April 2017: £255 at 160 g/km."""

    def delay(simulation):
        simulation.tax_benefit_system.parameters.gov.dft.vehicle_excise_duty.modern_registration_start.update(
            start="2015-01-01", value=[2030, 1, 1]
        )

    scenario = Scenario(simulation_modifier=delay)
    assert cars(2024, [car("2024-05-01", 160)], scenario) == [255]


@pytest.mark.parametrize("year", YEARS)
def test_drawn_cars_match_the_act(year):
    """200 drawn cars each year against the Act read directly."""
    rng = np.random.default_rng(year)
    over, under, standard, higher, electric_rate = FLAT[year]
    rows, expected = [], []
    for _ in range(200):
        registered = date(1995, 1, 1) + timedelta(days=int(rng.integers(0, 12_000)))
        fuel = str(
            rng.choice(["PETROL", "DIESEL_NON_RDE2", "ALTERNATIVE_FUEL", "ELECTRIC"])
        )
        co2 = 0 if fuel == "ELECTRIC" else int(rng.integers(1, 320))
        price = int(rng.choice([0, 40_000, 40_001, 50_000, 50_001, 90_000]))
        engine = int(rng.choice([0, 1_000, 1_549, 1_550, 3_000]))
        rows.append(car(registered.isoformat(), co2, fuel, price, engine))
        rate_year = registered.year - (registered.month < 4)
        nth = year - rate_year  # 0 for the first licence
        electric = fuel == "ELECTRIC"
        less = 10 if fuel == "ALTERNATIVE_FUEL" and year < 2025 else 0
        threshold = 50_000 if electric and year == 2026 else 40_000
        dear = price > threshold and 1 <= nth <= 5
        iso = registered.isoformat()
        if nth < 0:
            duty = 0
        elif iso < "2001-03-01":
            duty = under if engine <= 1_549 or electric else over
            if electric and year < 2025:
                duty = 0
        elif iso < "2017-04-01":
            table = GRADUATED_FIRST[year] if nth == 0 else GRADUATED[year]
            capped = min(co2, 225) if iso < "2006-03-23" else co2
            duty = max(band(LIMITS, table, capped) - less, 0)
        elif electric and year < 2025:
            duty = electric_rate if dear else 0
        elif nth == 0:
            diesel = fuel == "DIESEL_NON_RDE2" and year > 2017
            rates = MODERN_FIRST[year]
            table = [rates[0], *rates[2:], rates[-1]] if diesel else rates
            duty = max(band(MODERN_LIMITS, table, co2) - less, 0)
        elif dear and not (electric and iso < "2025-04-01"):
            duty = higher - less
        else:
            duty = standard - less
        expected.append(duty)
    assert cars(year, rows) == expected


def test_zero_emission_renewals_use_the_applicable_figure():
    diesel = "DIESEL_NON_RDE2"
    rows = [car("2018-04-01", 0, diesel, price) for price in (40_000, 40_001)]
    assert cars(2019, rows) == [0, 320]
    assert cars(2020, rows) == [0, 0]
    missing = {"car_first_registration_date": "2022-04-01"}
    rows = [car("2022-04-01", 0, diesel, price) for price in (40_000, 40_001)]
    assert cars(2023, [*rows, car("2022-04-01", 0), car("2022-04-01", 1), missing]) == [
        0,
        0,
        0,
        180,
        180,
    ]


def test_qualifying_taxis_avoid_only_the_higher_rate_from_april_2019():
    plug_in = car("2017-04-01", 30, "ALTERNATIVE_FUEL", 60_000)
    taxi = {**plug_in, "car_is_qualifying_taxi": True}
    assert cars(2018, [taxi, plug_in]) == [440, 440]
    assert cars(2019, [taxi, plug_in]) == [135, 440]
    assert cars(2019, [{**taxi, "car_co2_emissions": 0}]) == [145]
    ordinary = car("2022-04-01", 30, "ALTERNATIVE_FUEL", 60_000)
    qualifying = {**ordinary, "car_is_qualifying_taxi": True}
    assert cars(2023, [qualifying, ordinary]) == [170, 560]


def test_price_includes_qualifying_accessories_at_first_registration():
    rows = [car("2022-04-01", 120, price=40_000 + extra) for extra in (0, 1, 1_000)]
    assert cars(2023, rows) == [180, 570, 570]


@pytest.mark.parametrize(
    "year, registered, expected",
    [
        (2018, "2018-03-05", [0, 0, 310, 310, 310, 310]),
        (2019, "2019-03-05", [0, 0, 145, 320, 145, 320]),
        (2020, "2019-03-05", [0, 0, 0, 0, 0, 0]),
    ],
)
def test_electric_taxi_renewals(year, registered, expected):
    # Schedule 2 paragraphs 20G and 25 exclude expensive cars until April 2020.
    # Schedule 1 paragraph 1GE(5) leaves the standard rate under 1GD.
    rows = []
    for price in (40_000, 40_001, 50_001):
        electric = car(registered, 0, "ELECTRIC", price)
        rows.extend([{**electric, "car_is_qualifying_taxi": True}, electric])
    assert cars(year, rows) == expected


def test_delaying_taxi_exemption_restores_both_higher_rates():
    scenario = Scenario(
        parameter_changes={
            "gov.dft.vehicle_excise_duty.taxi_exemption_applies": {"2019": False}
        }
    )
    rows = [
        {**car("2019-03-05", co2, fuel, 50_001), "car_is_qualifying_taxi": True}
        for co2, fuel in [(0, "ELECTRIC"), (30, "ALTERNATIVE_FUEL")]
    ]
    assert cars(2019, rows, scenario) == [320, 440]


@pytest.mark.parametrize(
    "year, small, large",
    [(2016, 145, 235), (2023, 200, 325), (2026, 230, 375)],
)
def test_no_emissions_certificate_uses_general_rate(year, small, large):
    # Schedule 1 paragraphs 1, 1A and 1GA. Include a graduated renewal
    # and a high-priced second licence alongside the first licence.
    rows = [
        {
            **car(f"{registered}-05-01", 256, price=price, engine=cc),
            "car_has_no_emissions_certificate": True,
        }
        for registered, price in [(year, 60_000), (2010, 0), (year - 1, 60_000)]
        for cc in (1500, 1549, 1550)
    ]
    assert cars(year, rows) == [small, small, large] * 3


def test_no_certificate_is_distinct_from_missing_or_certified_zero():
    new = car("2023-05-01", 0, engine=1550)
    missing = {k: v for k, v in new.items() if k != "car_co2_emissions"}
    uncertified = {**missing, "car_has_no_emissions_certificate": True}
    assert cars(
        2023,
        [
            new,
            missing,
            uncertified,
            {**uncertified, "car_is_ved_exempt": True},
            {**uncertified, "car_co2_emissions": 0},
        ],
    ) == [0, 0, 325, 0, 325]


def test_full_year_off_road_and_sale():
    licensed = car("2010-05-01", 260)
    off_road = {"car_co2_emissions": 260}
    assert cars(2023, [licensed, off_road]) == pytest.approx([695, 0], abs=0.01)

    # Section 19 refunds eleven full months, leaving £695 / 12.
    sold = {**licensed, "car_vehicle_excise_duty": 57.92}
    assert cars(2023, [licensed]) == pytest.approx([695], abs=0.01)
    assert cars(2023, [sold]) == pytest.approx([57.92], abs=0.01)


def test_omitted_fuel_and_emissions_assume_petrol():
    renewal = {"car_first_registration_date": "2022-05-01", "car_list_price": 60_000}
    electric = {**renewal, "car_fuel_type": "ELECTRIC"}
    assert cars(2023, [renewal, electric]) == pytest.approx([570, 0], abs=0.01)


def test_motor_caravan_uses_general_rate():
    # Schedule 1 paragraph 1GA(1A) excludes motor caravans from 12 March 2020.
    new = car("2023-05-01", 256, engine=2300)
    caravan = {**new, "car_is_motor_caravan": True}
    uncertified = {**caravan, "car_has_no_emissions_certificate": True}
    small = {**caravan, "car_engine_size": 1549}
    rows = [new, caravan, uncertified, small]
    assert cars(2023, rows) == pytest.approx([2605, 325, 325, 200], abs=0.01)


@pytest.mark.parametrize(
    "registered, expected",
    [("2010-05-01", 790), ("2020-03-11", 200), ("2020-03-12", 375)],
)
def test_motor_caravans_registered_before_12_march_2020(registered, expected):
    caravan = {**car(registered, 256, engine=2300), "car_is_motor_caravan": True}
    assert cars(2026, [caravan]) == [expected]


NO_FIGURE = {"car_has_no_emissions_certificate": True}


@pytest.mark.parametrize(
    "registered, price, expected",
    [
        ("2026-05-01", 22_000, 10),
        ("2010-05-01", 22_000, 20),
        ("2022-05-01", 22_000, 200),
        ("2025-05-01", 60_000, 640),
        ("2025-05-01", 50_000, 200),
        ("2000-05-01", 0, 230),
    ],
)
def test_electric_car_without_a_figure(registered, price, expected):
    """Finance Act 2025 s. 71(3)(b) and (c): the missing figure counts as zero."""
    electric = car(registered, 0, "ELECTRIC", price)
    certified = dict(electric)
    del electric["car_co2_emissions"]
    entered_as_zero = {**electric, "car_fuel_type": "PETROL", "car_co2_emissions": 0}
    rows = [certified, {**electric, **NO_FIGURE}, {**entered_as_zero, **NO_FIGURE}]
    assert cars(2026, rows) == [expected] * 3


def test_only_a_zero_emission_car_gets_a_figure_of_zero():
    electric = {**car("2026-05-01", 0, "ELECTRIC"), **NO_FIGURE}
    petrol = {"car_first_registration_date": "2026-05-01", **NO_FIGURE}
    rows = [
        {**electric, "car_is_motor_caravan": True},
        electric,
        *[{**petrol, "car_engine_size": engine} for engine in (1_549, 1_550)],
        {**petrol, "car_engine_size": 1_550, "car_co2_emissions": 1},
    ]
    assert cars(2026, rows) == [230, 10, 230, 375, 375]


@pytest.mark.parametrize(
    "year, certified, no_figure",
    [(2018, 310, 0), (2019, 320, 0), (2020, 0, 0), (2024, 0, 0), (2025, 195, 195)],
)
def test_electric_car_without_a_figure_before_april_2025(year, certified, no_figure):
    """Exempt under Schedule 2 paragraph 20G, whose £40,000 limit covers only
    cars on the emissions schedules."""
    electric = car("2017-05-01", 0, "ELECTRIC", 60_000)
    rows = [electric, {**electric, **NO_FIGURE}]
    assert cars(year, rows) == [certified, no_figure]


@pytest.mark.parametrize("years", [25, 25.0])
def test_reformed_historic_vehicle_cutoff(years):
    scenario = Scenario(
        parameter_changes={
            "gov.dft.vehicle_excise_duty.historic_vehicle_cutoff": {"2023": years}
        }
    )
    rows = [car("1997-12-31", engine=2000), car("1998-01-01", engine=2000)]
    assert cars(2023, rows, scenario) == pytest.approx([0, 325], abs=0.01)
