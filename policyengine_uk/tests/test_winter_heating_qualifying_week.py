"""Winter heating payments read age in the September qualifying week.

A person must reach pensionable age "in or before the qualifying week", the
week beginning on the third Monday in September, and 80 likewise for the
higher amount: SI 2000/729 reg 2 (to 2023), SI 2024/869 regs 1(4), 2 and 3, SI
2025/969 regs 1(3), 2 and 3, NISR 2025/142, and SSI 2024/351 regs 2, 6 and 10.
"""

import datetime

import pytest

from policyengine_uk import Simulation

NATIONS = ("ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND")
# The last day of each qualifying week, from a calendar.
LAST_DAYS = {
    2015: 20150927,
    2016: 20160925,
    2017: 20170924,
    2018: 20180923,
    2019: 20190922,
    2020: 20200927,
    2021: 20210926,
    2022: 20220925,
    2023: 20230924,
    2024: 20240922,
    2025: 20250921,
    2026: 20260927,
}


def born(birth, year):
    """A person's age on 6 October, and their date of birth."""
    return {
        "age": year - birth // 10_000 - (birth % 10_000 > 1006),
        "date_of_birth": birth,
    }


def day_after(day):
    date = datetime.datetime.strptime(str(day), "%Y%m%d") + datetime.timedelta(1)
    return int(date.strftime("%Y%m%d"))


def payments(year, homes, **options):
    """Each home is (nation, [families]). Returns each person's payment."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for h, (nation, families) in enumerate(homes):
        members = []
        for f, family in enumerate(families):
            names = [f"p{h}_{f}_{i}" for i in range(len(family))]
            for name, person in zip(names, family):
                situation["people"][name] = {
                    # Enough income to be off every means-tested benefit.
                    "private_pension_income": {year: 25_000},
                    **{variable: {year: value} for variable, value in person.items()},
                }
            situation["benunits"][f"b{h}_{f}"] = {"members": names}
            members += names
        situation["households"][f"h{h}"] = {
            "members": members,
            "country": {year: nation},
        }
    simulation = Simulation(situation=situation, **options)
    return (
        simulation.calculate("winter_fuel_payment", year)
        + simulation.calculate("pension_age_winter_heating_payment", year)
    ).tolist()


@pytest.mark.parametrize("year", list(LAST_DAYS))
def test_last_day_of_the_qualifying_week(year):
    from policyengine_uk.utils.winter_heating import last_day_of_qualifying_week

    assert last_day_of_qualifying_week(year) == LAST_DAYS[year]


# Pensionable age is 66 for these births. In 2024 a relevant benefit is needed.
@pytest.mark.parametrize(
    "year, scotland",
    [(2021, 200), (2022, 200), (2023, 200), (2025, 203.40)],
)
def test_reaching_66_on_the_last_day_or_the_day_after(year, scotland):
    last = LAST_DAYS[year] - 66 * 10_000
    homes = [
        (nation, [[born(birth, year)]])
        for birth in (last, day_after(last), (year - 66) * 10_000 + 1001)
        for nation in NATIONS
    ]
    assert payments(year, homes) == pytest.approx(
        [200, 200, scotland, 200] + [0] * 8, abs=0.01
    )


@pytest.mark.parametrize(
    "year, lower, higher",
    [(2015, 200, 300), (2019, 200, 300), (2023, 200, 300), (2026, 211.15, 316.70)],
)
def test_reaching_80_on_the_last_day_or_the_day_after(year, lower, higher):
    last = LAST_DAYS[year] - 80 * 10_000
    homes = [
        (nation, [[born(birth, year)]])
        for birth in (last, day_after(last))
        for nation in ("ENGLAND", "SCOTLAND")
    ]
    assert payments(year, homes) == pytest.approx([300, higher, 200, lower], abs=0.01)


def test_table_3_ages_in_2026():
    # Born 27 June 1960: 66 years and 3 months on 27 September 2026, the last
    # day of the week. Born a day later: 28 September.
    homes = [("ENGLAND", [[born(birth, 2026)]]) for birth in (19600627, 19600628)]
    assert payments(2026, homes) == [200, 0]


def test_a_partner_too_late_leaves_the_full_amount():
    older, late = born(19500101, 2025), born(19591001, 2025)
    in_time = born(19590921, 2025)
    homes = [
        ("ENGLAND", [[older, late]]),
        ("ENGLAND", [[older, in_time]]),
        # Another family in the same home counts in the same way.
        ("WALES", [[older], [late]]),
        ("WALES", [[older], [in_time]]),
    ]
    assert payments(2025, homes) == [200, 0, 100, 100, 200, 0, 100, 100]


def test_2024_needs_the_age_and_a_benefit():
    # Entitled through Pension Credit: £218.15 a week less nothing.
    homes = [
        ("ENGLAND", [[{**born(birth, 2024), "private_pension_income": 0}]])
        for birth in (19580922, 19580923)
    ]
    assert payments(2024, homes) == [200, 0]


def test_whole_ages_and_an_entered_status_are_unchanged():
    homes = [
        ("ENGLAND", [[{"age": 65}]]),
        ("ENGLAND", [[{"age": 66}]]),
        ("ENGLAND", [[{"age": 80, "self_employment_income": -5_000}]]),
    ]
    assert payments(2025, homes) == [0, 200, 300]
    # Someone entered as over State Pension age stays so.
    entered = [("ENGLAND", [[{"age": 50, "is_SP_age": True}]])]
    assert payments(2025, entered) == [200]


def test_a_reform_of_the_higher_age():
    reform = {
        "gov.dwp.winter_fuel_payment.eligibility.higher_age_requirement": {"2025": 75}
    }
    homes = [("ENGLAND", [[born(birth, 2025)]]) for birth in (19500921, 19500922)]
    assert payments(2025, homes, reform=reform) == [300, 200]
