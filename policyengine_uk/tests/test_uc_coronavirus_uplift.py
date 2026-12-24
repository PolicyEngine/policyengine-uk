"""The £20-a-week Universal Credit uplift, 2020 to 2021 (#3412).

SI 2020/371 reg 3 replaced the standard allowance for the whole of 2020-21.
SI 2021/313 reg 2(1) added £86.67 for each assessment period ending from 6
April to 5 October 2021: six of the twelve that end in 2021-22.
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
            person = {"age": age, **((facts or {}) if j == 0 else {})}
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
    # £411.51 x 6 + £324.84 x 6.
    award = simulation.calculate("universal_credit", 2021)
    assert list(award) == pytest.approx([4_418.10], abs=0.01)


def test_the_whole_year_uplift_of_2020_21_stays():
    award = simulate([[40]], 2020).calculate("universal_credit", 2020)
    assert list(award) == pytest.approx([409.89 * 12], abs=0.01)


def test_an_award_the_shorter_uplift_no_longer_covers_ends():
    # Unearned income of £4,418 leaves 10p; £4,600 leaves nothing, though the
    # full-year uplift would have left £338.12.
    for income, left in [(4_418, 0.10), (4_600, 0)]:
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


def test_a_reform_to_another_years_amount_is_used_as_given():
    reform = {
        "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": {"2024": 500}
    }
    result = simulate([[40]], 2024, reform=reform).calculate(
        "uc_standard_allowance", 2024
    )
    assert list(result) == pytest.approx([6_000])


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
