"""Vehicle Excise and Registration Act 1994, Schedule 1 paragraphs 1 and 1ZA."""

import pytest

from policyengine_uk import Simulation


def duty(year, people, country="NORTHERN_IRELAND", homes=None):
    """Each person's duty. An input given as a dictionary has years of its own.

    Everyone lives in one home, unless ``homes`` lists the people of each."""
    names = list(people)
    homes = homes or [names]
    simulation = Simulation(
        situation={
            "people": {
                name: {
                    key: value if isinstance(value, dict) else {year: value}
                    for key, value in inputs.items()
                }
                for name, inputs in people.items()
            },
            "benunits": {name: {"members": [name]} for name in names},
            "households": {
                home[0]: {"members": home, "country": {year: country}} for home in homes
            },
        }
    )
    return simulation.calculate("car_vehicle_excise_duty", year).tolist()


MOTORIST = dict(
    age=44,
    pip_m_category="STANDARD",
    car_first_registration_date="2022-05-01",
    car_fuel_type="PETROL",
    car_list_price=22000,
    car_engine_size=1550,
    car_is_ved_exempt=False,
    car_has_no_emissions_certificate=True,
)


@pytest.mark.parametrize(
    "year, changes, main, full",
    [
        (2026, {}, 200, 375),
        (2026, dict(car_engine_size=1549), 200, 230),
        (
            2026,
            dict(car_has_no_emissions_certificate=False, car_co2_emissions=140),
            200,
            200,
        ),
        (
            2023,
            dict(
                car_first_registration_date="2023-05-01",
                car_has_no_emissions_certificate=False,
                car_co2_emissions=256,
            ),
            0,
            2605,
        ),
        # Vehicle Excise and Registration Act 1994, Sch 2 para 1A: built over 40 years ago, so £0 in 2026-27.
        (2026, dict(car_first_registration_date="1960-05-01"), 0, 0),
        (2026, dict(car_is_ved_exempt=True), 0, 0),
        (
            2024,
            dict(car_has_no_emissions_certificate=False, car_co2_emissions=0),
            190,
            0,
        ),
        (
            2024,
            dict(
                car_has_no_emissions_certificate=False,
                car_co2_emissions=90,
                car_list_price=60000,
                car_fuel_type="ALTERNATIVE_FUEL",
                car_is_qualifying_taxi=True,
            ),
            590,
            180,
        ),
        (
            2026,
            dict(
                car_first_registration_date="2026-05-01",
                car_has_no_emissions_certificate=False,
                car_fuel_type="DIESEL_NON_RDE2",
            ),
            10,
            135,
        ),
    ],
)
def test_standard_mobility(year, changes, main, full):
    car = MOTORIST | changes
    assert duty(year, {"driver": car}) == [main]
    for answer, amount in [("YES", full / 2), ("NO", full)]:
        assert duty(
            year, {"driver": dict(car, car_ved_reduction=answer)}
        ) == pytest.approx([amount], abs=0.01)


def test_second_car_in_another_family():
    other = dict(MOTORIST, pip_m_category="NONE")
    people = {"driver": dict(MOTORIST, car_ved_reduction="YES"), "other": other}
    assert duty(2026, people) == pytest.approx([187.50, 200], abs=0.01)
    other["car_ved_reduction"] = "NO"
    assert duty(2026, people) == pytest.approx([187.50, 375], abs=0.01)


def test_scottish_standard_mobility():
    car = dict(MOTORIST, pip_m_category="NONE", adp_mobility_category="STANDARD")
    assert duty(2026, {"driver": car}, "SCOTLAND") == [200]
    car["car_ved_reduction"] = "YES"
    assert duty(2026, {"driver": car}, "SCOTLAND") == pytest.approx([187.50], abs=0.01)


@pytest.mark.parametrize("category", ["NONE", "ENHANCED"])
def test_no_standard_mobility(category):
    car = dict(MOTORIST, pip_m_category=category)
    assert duty(2026, {"driver": car}) == pytest.approx([375], abs=0.01)


@pytest.mark.parametrize(
    "award, country",
    [
        ("pip_m", "NORTHERN_IRELAND"),
        ("pip", "NORTHERN_IRELAND"),
        ("adp_mobility", "SCOTLAND"),
        ("adult_disability_payment", "SCOTLAND"),
    ],
)
def test_mobility_award_entered_as_an_amount(award, country):
    """52 weeks at £30.30, the standard mobility rate in 2026-27."""
    car = dict(MOTORIST, pip_m_category="NONE", **{award: 52 * 30.30})
    assert duty(2026, {"driver": car}, country) == [200]
    for answer, amount in [("YES", 187.50), ("NO", 375)]:
        assert duty(
            2026, {"driver": dict(car, car_ved_reduction=answer)}, country
        ) == pytest.approx([amount], abs=0.01)


@pytest.mark.parametrize("award", ["pip_dl", "adp_daily_living"])
def test_daily_living_award_entered_as_an_amount(award):
    car = dict(MOTORIST, pip_m_category="NONE", **{award: 4_000})
    assert duty(2026, {"driver": car}) == pytest.approx([375], abs=0.01)


# Weekly rates in 2026-27, for 52 weeks: PIP and Adult Disability Payment.
STANDARD, ENHANCED = 52 * 30.30, 52 * 80.00
DAILY_LIVING, DAILY_LIVING_ENHANCED = 52 * 76.70, 52 * 114.60


@pytest.mark.parametrize(
    "total, mobility, daily_living, prefix, country",
    [
        ("pip", "pip_m", "pip_dl", "pip_m", "NORTHERN_IRELAND"),
        (
            "adult_disability_payment",
            "adp_mobility",
            "adp_daily_living",
            "adp_mobility",
            "SCOTLAND",
        ),
    ],
)
def test_every_award_entry(total, mobility, daily_living, prefix, country):
    """The table for unanswered cars in docs/engineering/excise-duties.md."""
    category = f"{prefix}_category"
    full = [
        {},
        {daily_living: DAILY_LIVING},
        {total: DAILY_LIVING, daily_living: DAILY_LIVING},
        {mobility: 0},
        {total: 0},
        {category: "ENHANCED", mobility: ENHANCED},
        {
            category: "ENHANCED",
            total: DAILY_LIVING + ENHANCED,
            daily_living: DAILY_LIVING,
        },
    ]
    previous = [
        {category: "STANDARD", mobility: 0},
        {category: "STANDARD", mobility: STANDARD},
        {category: {2024: "STANDARD"}},
        {"pip_m_points": 9},
        {mobility: STANDARD},
        {mobility: ENHANCED},
        {total: DAILY_LIVING},
        {total: DAILY_LIVING + STANDARD, daily_living: DAILY_LIVING},
        {category: "ENHANCED", mobility: STANDARD},
        {category: "ENHANCED", total: DAILY_LIVING + STANDARD},
        {category: "ENHANCED", total: DAILY_LIVING_ENHANCED + STANDARD},
        {total: STANDARD, daily_living: DAILY_LIVING},
    ]
    car = dict(MOTORIST, pip_m_category="NONE")
    for rows, expected in [(full, 375), (previous, 200)]:
        for award in rows:
            assert duty(2026, {"driver": car | award}, country) == [expected], award


@pytest.mark.parametrize("category", ["pip_m_category", "adp_mobility_category"])
def test_enhanced_category_without_an_amount(category):
    car = dict(MOTORIST, pip_m_category="NONE", has_transferred_to_adp=True)
    for country in ("SCOTLAND", "NORTHERN_IRELAND"):
        assert duty(2026, {"driver": car | {category: "ENHANCED"}}, country) == [375]


@pytest.mark.parametrize("share, expected", [(0.89, 200), (0.91, 375), (1.11, 200)])
def test_enhanced_category_at_a_tenth_from_the_enhanced_rate(share, expected):
    car = dict(MOTORIST, pip_m_category="ENHANCED", pip_m=share * ENHANCED)
    assert duty(2026, {"driver": car}) == [expected]


TRANSFERRED = dict(
    MOTORIST, pip_m_category={2022: "ENHANCED"}, has_transferred_to_adp=True
)


@pytest.mark.parametrize("award", ["adp_mobility", "adult_disability_payment"])
def test_standard_award_after_a_transfer_from_enhanced_pip(award):
    car = dict(TRANSFERRED, **{award: STANDARD})
    assert duty(2026, {"driver": car}, "SCOTLAND") == [200]
    for answer, amount in [("YES", 187.50), ("NO", 375)]:
        assert duty(
            2026, {"driver": dict(car, car_ved_reduction=answer)}, "SCOTLAND"
        ) == pytest.approx([amount], abs=0.01)


@pytest.mark.parametrize("award", ["adp_mobility", "adult_disability_payment"])
def test_enhanced_award_after_a_transfer(award):
    """Enhanced PIP leaves full duty. Standard PIP keeps the previous charge."""
    car = dict(TRANSFERRED, **{award: ENHANCED})
    assert duty(2026, {"driver": car}, "SCOTLAND") == [375]
    car["pip_m_category"] = {2022: "STANDARD"}
    assert duty(2026, {"driver": car}, "SCOTLAND") == [200]


def test_standard_pip_after_an_enhanced_scottish_award():
    car = dict(MOTORIST, adp_mobility_category={2023: "ENHANCED"}, pip_m=STANDARD)
    car["pip_m_category"] = "NONE"
    assert duty(2026, {"driver": car}, "ENGLAND") == [200]


@pytest.mark.parametrize("earlier", ["STANDARD", "ENHANCED"])
def test_total_with_a_daily_living_category_from_an_earlier_year(earlier):
    """The category gives £3,988.40 or £5,959.20, more than the whole award."""
    car = dict(MOTORIST, pip_m_category="NONE", pip_dl_category={2022: earlier})
    assert duty(2026, {"driver": car | {"pip": STANDARD}}) == [200]


def test_each_person_and_each_benefit_is_judged_alone():
    none = dict(MOTORIST, pip_m_category="NONE")
    transferred = dict(TRANSFERRED, adp_mobility=STANDARD)
    enhanced = dict(MOTORIST, pip_m_category="ENHANCED", pip_m=ENHANCED)
    people = {"first": enhanced, "second": dict(none, pip_m=0)}
    assert duty(2026, people) == [375, 375]
    people["second"] = dict(none, pip_m=STANDARD)
    assert duty(2026, people) == [200, 200]
    people = {"first": transferred, "second": dict(none, adp_mobility=0)}
    assert duty(2026, people, "SCOTLAND") == [200, 200]
    # A negative remainder of one benefit doesn't cancel the other's mobility.
    both = dict(none, pip=0, pip_dl=DAILY_LIVING, adp_mobility=STANDARD)
    assert duty(2026, {"driver": both}, "SCOTLAND") == [200]


@pytest.mark.parametrize(
    "changes, main, full",
    [
        (dict(car_fuel_type="ELECTRIC"), 200, 200),
        (dict(car_is_motor_caravan=True), 200, 375),
        (dict(car_is_motor_caravan=True, car_fuel_type="ELECTRIC"), 200, 230),
    ],
)
def test_electric_cars_and_motor_caravans(changes, main, full):
    car = MOTORIST | changes
    assert duty(2026, {"driver": car}) == [main]
    for answer, amount in [("YES", full / 2), ("NO", full)]:
        assert duty(
            2026, {"driver": dict(car, car_ved_reduction=answer)}
        ) == pytest.approx([amount], abs=0.01)


def test_mobility_and_answers_are_local_to_each_household():
    cars = {
        "eligible": dict(MOTORIST, car_ved_reduction="YES"),
        "unanswered": MOTORIST,
        "ordinary": dict(MOTORIST, pip_m_category="NONE"),
    }
    homes = [[name] for name in cars]
    assert duty(2026, cars, homes=homes) == pytest.approx([187.50, 200, 375], abs=0.01)


NO_CATEGORY = {key: MOTORIST[key] for key in MOTORIST if key != "pip_m_category"}


@pytest.mark.parametrize("homes", [None, [["driver"], ["partner"]]])
@pytest.mark.parametrize(
    "total, mobility, daily_living, country",
    [
        ("pip", "pip_m", "pip_dl", "ENGLAND"),
        (
            "adult_disability_payment",
            "adp_mobility",
            "adp_daily_living",
            "SCOTLAND",
        ),
    ],
)
def test_mobility_amount_beside_another_persons_total(
    total, mobility, daily_living, country, homes
):
    """The other person's total gives the driver a total of zero."""
    partner = {
        "age": 42,
        total: DAILY_LIVING_ENHANCED,
        daily_living: DAILY_LIVING_ENHANCED,
    }
    car = NO_CATEGORY | {mobility: STANDARD}
    people = {"driver": car, "partner": partner}
    assert duty(2026, people, country, homes) == [200, 0]
    for answer, amount in [("YES", 187.50), ("NO", 375)]:
        people["driver"] = car | {"car_ved_reduction": answer}
        assert duty(2026, people, country, homes) == pytest.approx(
            [amount, 0], abs=0.01
        )


@pytest.mark.parametrize("homes", [None, [["driver"], ["partner"]]])
@pytest.mark.parametrize("theirs", ["NONE", "STANDARD", "ENHANCED"])
@pytest.mark.parametrize("years", [{2026}, {2024}, {2024, 2026}])
@pytest.mark.parametrize(
    "category, country",
    [("pip_m_category", "ENGLAND"), ("adp_mobility_category", "SCOTLAND")],
)
def test_earlier_category_beside_another_persons(
    category, country, years, theirs, homes
):
    """The other person's category gives the driver NONE for the same year."""
    car = NO_CATEGORY | {category: {2022: "STANDARD"}}
    partner = {"age": 42, category: dict.fromkeys(years, theirs)}
    people = {"driver": car, "partner": partner}
    assert duty(2026, people, country, homes) == [200, 0]
    people["driver"] = car | {"car_ved_reduction": "YES"}
    assert duty(2026, people, country, homes) == pytest.approx([187.50, 0], abs=0.01)


def test_points_beside_another_persons_category():
    """Eight to eleven points are standard mobility, twelve are enhanced."""
    partner = {"age": 42, "pip_m_category": "ENHANCED"}
    for points, expected in [(7, 375), (8, 200), (11, 200), (12, 375)]:
        car = NO_CATEGORY | {"pip_m_points": points}
        assert duty(2026, {"driver": car, "partner": partner}) == [expected, 0]


@pytest.mark.parametrize("category", ["pip_m_category", "adp_mobility_category"])
def test_earlier_standard_category(category):
    """ENHANCED for the year replaces it. NONE may be another person's doing, and
    a category for a later year says nothing about this one."""
    for now, expected in [("ENHANCED", 375), ("NONE", 200)]:
        car = NO_CATEGORY | {category: {2024: "STANDARD", 2026: now}}
        assert duty(2026, {"driver": car}, "SCOTLAND") == [expected]
    car = NO_CATEGORY | {category: {2026: "NONE", 2028: "STANDARD"}}
    assert duty(2026, {"driver": car}, "SCOTLAND") == [375]


@pytest.mark.parametrize(
    "total, country",
    [("pip", "ENGLAND"), ("adult_disability_payment", "SCOTLAND")],
)
@pytest.mark.parametrize(
    "award, expected",
    [
        # Standard mobility and enhanced daily living for 56 weeks: £8,114.40,
        # which leaves £4,126.00 after daily living at the old standard rate.
        (56 * (30.30 + 114.60), 200),
        # Enhanced mobility and standard daily living for 52 weeks: £8,148.40.
        (52 * (80.00 + 76.70), 375),
    ],
)
def test_total_beside_categories_from_an_earlier_year(total, country, award, expected):
    old = dict(pip_m_category={2024: "ENHANCED"}, pip_dl_category={2024: "STANDARD"})
    car = NO_CATEGORY | old | {total: award}
    car["has_transferred_to_adp"] = country == "SCOTLAND"
    assert duty(2026, {"driver": car}, country) == [expected]


@pytest.mark.parametrize(
    "country", ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
)
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("points", [7, 8, 10, 11, 12])
def test_older_mobility_points(country, reverse, points):
    driver = NO_CATEGORY | {
        "car_first_registration_date": "2025-05-01",
        "car_engine_size": 1549,
        "pip_m_points": {2023: points},
    }
    partner = {"age": 42, "pip_m_category": {2024: "ENHANCED"}}
    people = {"driver": driver, "partner": partner}
    # Schedule 1 paragraphs 1 and 1ZA. Standard mobility halves £220.
    expected = [110 if 8 <= points < 12 else 220, 0]
    if reverse:
        people = dict(reversed(people.items()))
        expected.reverse()
    assert duty(2025, people, country) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "changes, expected",
    [
        ({"car_first_registration_date": "1960-05-01"}, 0),
        ({"car_list_price": 60000}, 180),
        ({"car_ved_reduction": "YES"}, 180),
        ({"car_ved_reduction": "NO"}, 360),
        ({"pip_m_points": {2023: 8, 2024: 0}}, 360),
        ({"pip_m_category": {2023: "ENHANCED"}}, 360),
    ],
)
def test_recovered_points_keep_exemptions_and_own_answers(changes, expected):
    # No certificate, 1,550 cc in 2025. General rate £360, half £180.
    driver = NO_CATEGORY | {"pip_m_points": {2023: 8}} | changes
    partner = {"age": 42, "pip_m_category": {2024: "ENHANCED"}}
    assert duty(2025, {"driver": driver, "partner": partner}) == pytest.approx(
        [expected, 0], abs=0.01
    )
