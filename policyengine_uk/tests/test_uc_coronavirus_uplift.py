"""The £20-a-week Universal Credit uplift, 2020 to 2021 (#3412).

SI 2020/371 reg 3, with SI 2020/397 reg 2(1), replaced the standard allowance
from the first assessment period ending on or after 6 April 2020 to the end of
that tax year.
SI 2021/313 reg 2(1) added £86.67 for each assessment period ending from 6
April to 5 October 2021: six of the twelve that end in 2021-22. SR 2021/67 reg
2(1) says the same for Northern Ireland.
"""

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
INCREASE = "gov.dwp.universal_credit.standard_allowance.temporary_increase"
# Monthly amounts in UC Regs 2013 reg 36: under 25, 25 or over, both under 25,
# and either 25 or over. For 2020-21, those SI 2020/371 substituted. For
# 2021-22, the amounts without the increase, in force from 6 October 2021.
AMOUNTS = {
    2015: (251.77, 317.82, 395.20, 498.89),
    2019: (251.77, 317.82, 395.20, 498.89),
    2020: (342.72, 409.89, 488.59, 594.04),
    2021: (257.33, 324.84, 403.93, 509.91),
    2022: (265.31, 334.91, 416.45, 525.72),
    2026: (338.58, 424.90, 528.34, 666.97),
}
FAMILIES = [[22], [40], [22, 23], [40, 22]]


def annual(year, family):
    months_with_increase = 6 if year == 2021 else 0
    return AMOUNTS[year][family] * 12 + 86.67 * months_with_increase


def simulate(families, year, reform=None, facts=None):
    """Families of adults, one for each home, in the four nations in turn."""
    people, benunits, homes = {}, {}, {}
    for i, ages in enumerate(families):
        names = [f"p{i}_{j}" for j in range(len(ages))]
        for j, (name, age) in enumerate(zip(names, ages)):
            # Every family here is one person or a couple. The model presumes a
            # much younger adult is the elder's child unless told otherwise.
            person = {
                "age": age,
                "is_claimant_or_partner": True,
                **((facts or {}) if j == 0 else {}),
            }
            people[name] = {key: {year: value} for key, value in person.items()}
        benunits[f"b{i}"] = {"members": names}
        homes[f"h{i}"] = {
            "members": names,
            "region": {year: REGIONS[i % len(REGIONS)]},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": homes},
        reform=reform,
    )


@pytest.mark.parametrize("year", sorted(AMOUNTS))
def test_the_allowance_for_each_family_in_each_nation(year):
    families = [ages for ages in FAMILIES for _ in REGIONS]
    result = simulate(families, year).calculate("uc_standard_allowance", year)
    expected = [annual(year, f) for f in range(4) for _ in REGIONS]
    assert list(result) == pytest.approx(expected, abs=0.01)


def test_household_in_the_issue():
    simulation = simulate([[40]], 2021)
    # £411.51 x 6 + £324.84 x 6, less £1.62: the first assessment period began
    # before the rates of 12 April 2021 (SI 2021/162 art 1(3)(p)).
    award = simulation.calculate("universal_credit", 2021)
    assert list(award) == pytest.approx([4_416.48], abs=0.01)


def test_the_whole_year_uplift_of_2020_21_stays():
    award = simulate([[40]], 2020).calculate("universal_credit", 2020)
    assert list(award) == pytest.approx([409.89 * 12], abs=0.01)


def test_an_award_the_shorter_uplift_no_longer_covers_ends():
    # In 2021-22 the model takes each month's income, to the penny, from that
    # month's allowance. £4,600 a year, or £383.33 a month, leaves £26.56 in the
    # first and £28.18 in the next five, with the increase, and nothing in the rest,
    # though the full-year uplift would have left £338.12. £4,938.12 a year uses
    # up the higher allowance too.
    for income, left in [(4_418, 258.42), (4_600, 167.46), (4_938.12, 0)]:
        simulation = simulate([[40]], 2021, facts={"maternity_allowance": income})
        award = simulation.calculate("universal_credit", 2021)
        assert list(award) == pytest.approx([left], abs=0.01)


@pytest.mark.parametrize("months, gain", [(12, 6), (6, 0), (0, -6)])
def test_a_reform_to_its_length(months, gain):
    reform = {f"{INCREASE}.months": {"2021": months}}
    result = simulate(FAMILIES, 2021, reform=reform).calculate(
        "uc_standard_allowance", 2021
    )
    expected = [annual(2021, family) + 86.67 * gain for family in range(4)]
    assert list(result) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "year, amount, expected",
    [
        (2024, 500, 6_000),
        # In 2021-22 the increase comes on top of the reformed amount.
        (2021, 500, 6_000 + 520.02),
        (2021, 324.84, 4_418.10),
        (2021, 0, 520.02),
    ],
)
def test_a_reform_to_the_amount(year, amount, expected):
    path = "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD"
    simulation = simulate([[40]], year, reform={path: {str(year): amount}})
    result = simulation.calculate("uc_standard_allowance", year)
    assert list(result) == pytest.approx([expected], abs=0.01)


@pytest.mark.parametrize("increase", [0, 100])
def test_a_reform_to_the_increase_moves_the_allowance_the_same_way(increase):
    reform = {f"{INCREASE}.amount": {"2021": increase}}
    result = simulate([[40]], 2021, reform=reform).calculate(
        "uc_standard_allowance", 2021
    )
    assert list(result) == pytest.approx([324.84 * 12 + 6 * increase], abs=0.01)


@settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    year=st.sampled_from([2020, 2021, 2022]),
    families=st.lists(
        st.lists(st.integers(18, 64), min_size=1, max_size=2), min_size=4, max_size=24
    ),
)
def test_drawn_families(year, families):
    result = simulate(families, year).calculate("uc_standard_allowance", year)
    for ages, amount in zip(families, result):
        family = 2 * (len(ages) - 1) + (max(ages) >= 25)
        assert amount == pytest.approx(annual(year, family), abs=0.01)
