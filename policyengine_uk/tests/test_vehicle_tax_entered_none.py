"""Vehicle Excise and Registration Act 1994, Schedule 1 paragraphs 1, 1ZA and 1GC."""

import pytest

from policyengine_uk import Simulation

CAR = dict(
    age=35,
    employment_income=32000,
    car_fuel_type="PETROL",
    car_list_price=30000,
    car_co2_emissions=256,
)
PARTNER = dict(age=38, pip_m_category={2025: "ENHANCED"})


def duty(driver, partner=None, *, separate=False, year=2026, country="ENGLAND"):
    people = {"driver": CAR | {"car_first_registration_date": f"{year}-05-01"} | driver}
    if partner:
        people["partner"] = partner
    groups = [[name] for name in people] if separate else [list(people)]
    sim = Simulation(
        situation={
            "people": {
                name: {
                    k: v if isinstance(v, dict) else {year: v} for k, v in facts.items()
                }
                for name, facts in people.items()
            },
            "benunits": {group[0]: {"members": group} for group in groups},
            "households": {
                group[0]: {"members": group, "country": {year: country}}
                for group in groups
            },
        }
    )
    return sim.calculate("car_vehicle_excise_duty", year)[0]


@pytest.mark.parametrize(
    "partner,separate", [(None, False), (PARTNER, False), (PARTNER, True)]
)
@pytest.mark.parametrize("entered", [True, False])
def test_driver_category(partner, separate, entered):
    driver = dict(pip_m_points={2024: 8})
    if entered:
        driver["pip_m_category"] = {2025: "NONE"}
    # Over 255 g/km: £5,690. Only hidden, continuing points infer half.
    # A different home leaves the points visible, as for a driver alone.
    # Without a confirmed qualifying car, retain the para 1GC rate (#3942).
    assert duty(driver, partner, separate=separate) == (
        5690.0000 if entered or not partner or separate else 2845.0000
    )


@pytest.mark.parametrize("age,expected", [(75, 5690), (45, 2845)])
@pytest.mark.parametrize(
    "history",
    [
        dict(pip_m_points={2021: 8, 2022: 0, 2024: 8}),
        dict(pip_dl_category={2023: "STANDARD"}, pip_m_points={2024: 8}),
    ],
)
def test_pension_limit(history, age, expected):
    # SI 2013/377 reg 26: no mobility award in the preceding year.
    assert duty(dict(age=age, **history), PARTNER | {"age": 72}) == expected


@pytest.mark.parametrize(
    "year,start,alone,full",
    [(2015, 2015, True, 1100), (2015, 2014, False, 1100), (2016, 2015, False, 1120)],
)
@pytest.mark.parametrize("country", ["NORTHERN_IRELAND", "WALES"])
def test_commencement(year, start, alone, full, country):
    # SR 2016/215 art 3 and Schedule 1 para 1B. Visible standard
    # awards keep the pre-2024 calculation when use is unanswered.
    partner = None if alone else dict(age=38, pip_m_category={start: "ENHANCED"})
    expected = full if country == "NORTHERN_IRELAND" else (0 if alone else full / 2)
    assert (
        duty(dict(age=40, pip_m_points={start: 8}), partner, year=year, country=country)
        == expected
    )


@pytest.mark.parametrize(
    "category,expected", [("ENHANCED", 5690), ("NONE", 5690), (None, 2845)]
)
def test_scottish_category(category, expected):
    driver = dict(age=45, pip_m_points={2022: 8})
    if category:
        driver["adp_mobility_category"] = {2023: category}
    partner = dict(
        age=42,
        pip_m_category={2022: "ENHANCED"},
        adp_mobility_category={2025: "ENHANCED"},
    )
    assert duty(driver, partner, country="SCOTLAND") == expected


@pytest.mark.parametrize(
    "car,full",
    [
        (dict(car_fuel_type="ELECTRIC", car_is_qualifying_taxi=True), 200),
        (dict(car_has_no_emissions_certificate=True, car_engine_size=1549), 230),
        (dict(car_is_motor_caravan=True, car_engine_size=2000), 375),
    ],
)
@pytest.mark.parametrize("answer", [None, "YES", "NO"])
def test_used_import(car, full, answer):
    # Paragraph 1GE excludes qualifying taxis from the supplement.
    # Paragraph 1 charges £230 up to 1,549 cc and £375 above it.
    driver = (
        dict(
            pip_m_category="STANDARD",
            car_is_used_import=True,
            car_list_price=55000,
            car_co2_emissions=-1,
        )
        | car
    )
    if answer:
        driver["car_ved_reduction"] = answer
    assert duty(driver) == (full / 2 if answer == "YES" else full)
