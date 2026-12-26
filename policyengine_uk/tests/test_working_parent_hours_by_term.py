"""England's working parent hours change on the days the law changed them.

- 1 September 2017: 30 hours a week begin for 3- and 4-year-olds (SI 2017/785).
- 1 April 2024: 15 hours from age two; 1 September 2024: from nine months (SI
  2023/1330 reg 2(5)).
- 1 September 2025: 30 hours, 1,140 a year, at every age (reg 2(8)(a)).

Hours start on the first 1 January, 1 April or 1 September after the birthday
(SI 2022/1134 reg 27) and stop when a child starts reception, in the September
after the fourth birthday. The model gives each of the year's three terms a
third of 38 weeks, at the year's hourly rate for the child's age in that term.
The rates begin in April 2024, and earlier years use them.
"""

from datetime import date

import numpy as np
import pytest

from policyengine_uk import Simulation

# Hourly rates under 2, at 2, and at 3 and 4.
RATES = {
    2024: (11.22, 8.28, 5.88),
    2025: (11.54, 8.53, 6.12),
    2026: (12.04, 8.90, 6.61),
}
TOTAL = "extended_childcare_entitlement_total_per_child"
TOP_UP = "extended_childcare_entitlement_per_child"
SHARE = "extended_childcare_entitlement_term_share"


def simulate(year, families, variables, reform=None):
    """One simulation of many households: each is (region, benefit units), and
    a benefit unit is a list of people's inputs. Returns each variable's
    values, and (household, benefit unit, person) for each person."""
    people, benunits, households, index = {}, {}, {}, []
    for h, (region, units) in enumerate(families):
        members = []
        for b, unit in enumerate(units):
            names = [f"p{h}_{b}_{i}" for i in range(len(unit))]
            for i, (name, inputs) in enumerate(zip(names, unit)):
                people[name] = {k: {year: v} for k, v in inputs.items()}
                index.append((h, b, i))
            benunits[f"b{h}_{b}"] = {"members": names}
            members += names
        households[f"h{h}"] = {"members": members, "region": {year: region}}
    situation = {"people": people, "benunits": benunits, "households": households}
    sim = Simulation(situation=situation, reform=reform)
    return {v: np.asarray(sim.calculate(v, year)) for v in variables}, index


NATIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
PARENT = dict(age=35, employment_income=60_000, is_parent=True)


def child(born, year):
    age = year - born.year - ((10, 6) < (born.month, born.day))
    return dict(age=age, date_of_birth=int(born.strftime("%Y%m%d")))


def reaches(born, months):
    """The day a child reaches an age in months. Birthdays here are never
    after the 28th, so the day always exists."""
    total = born.year * 12 + born.month - 1 + months
    return date(total // 12, total % 12 + 1, born.day)


def statutory_hours(born, start):
    """Weekly hours in the term that begins on ``start``."""
    if start < date(2017, 9, 1):
        return 0
    if start < date(2024, 4, 1):
        bands = [(36, 30)]
    elif start < date(2024, 9, 1):
        bands = [(24, 15), (36, 30)]
    elif start < date(2025, 9, 1):
        bands = [(9, 15), (36, 30)]
    else:
        bands = [(9, 30)]
    school = date(born.year + 4 + (born.month >= 9), 9, 1)
    hours = 0
    for months, weekly in bands:
        if reaches(born, months) < start < school:
            hours = weekly
    return hours


def statutory_value(born, year):
    under_two, two, three = RATES[max(year, 2024)]
    value = 0
    for start in (date(year, 4, 1), date(year, 9, 1), date(year + 1, 1, 1)):
        rate = under_two
        if reaches(born, 24) < start:
            rate = two
        if reaches(born, 36) < start:
            rate = three
        value += statutory_hours(born, start) * 38 / 3 * rate
    return value


def test_a_one_year_old_gets_30_hours_from_september_2025():
    """2025-26, born 6 April 2024: £11.54 x 38 x (15 + 30 + 30) / 3 =
    £10,963.00. The model used to give 15 hours all year, £6,577.80."""
    result, _ = simulate(
        2025, [("LONDON", [[PARENT, child(date(2024, 4, 6), 2025)]])], [TOTAL]
    )
    assert result[TOTAL] == pytest.approx([0, 10_963.00], abs=0.01)


def test_hours_from_nine_months_start_in_september_2024():
    """2024-25, born 6 April 2023: £11.22 x 38 x (0 + 15 + 15) / 3 = £4,263.60.
    The model used to give nothing."""
    result, _ = simulate(
        2024, [("LONDON", [[PARENT, child(date(2023, 4, 6), 2024)]])], [TOTAL, SHARE]
    )
    assert result[TOTAL] == pytest.approx([0, 4_263.60], abs=0.01)
    assert result[SHARE][1] == pytest.approx(2 / 3)


@pytest.mark.parametrize(
    "year, top_up",
    # 15 hours above the universal 15, at the 2024 rate of £5.88: nothing
    # before September 2017, two terms in 2017-18 and three after that.
    # £5.88 x 38 x 15 = £3,351.60, and two thirds of it £2,234.40.
    [(2015, 0), (2016, 0), (2017, 2_234.40), (2018, 3_351.60)],
)
def test_the_scheme_starts_in_september_2017(year, top_up):
    """A child who turned 3 in January, and has the universal hours all year."""
    result, _ = simulate(
        year,
        [("LONDON", [[PARENT, child(date(year - 3, 1, 15), year)]])],
        [
            TOP_UP,
            "extended_childcare_entitlement_eligible",
            "universal_childcare_entitlement",
        ],
    )
    assert result[TOP_UP] == pytest.approx([0, top_up], abs=0.01)
    assert bool(result["extended_childcare_entitlement_eligible"][0]) == (year >= 2017)
    assert result["universal_childcare_entitlement"][1] == pytest.approx(
        3_351.60, abs=0.01
    )


@pytest.mark.parametrize("year", range(2015, 2027))
def test_random_children_match_the_calendar(year):
    """Every year, one to three children and sometimes a second family, born on
    any day including the days on either side of each limit. Nothing outside
    England."""
    rng = np.random.default_rng(year)
    edges = [(m, d) for m in (1, 4, 6, 9, 12) for d in (1, 2)] + [(8, 28), (3, 28)]
    families, expected = [], []
    for h in range(60):
        region = NATIONS[h % 4] if h % 3 == 0 else "LONDON"
        units = []
        for _ in range(1 + h % 2):
            unit = [PARENT]
            expected.append(0)
            for _ in range(rng.integers(1, 4)):
                if rng.random() < 0.5:
                    month, day = edges[rng.integers(len(edges))]
                else:
                    month, day = int(rng.integers(1, 13)), int(rng.integers(1, 29))
                born = date(year - int(rng.integers(1, 5)), month, day)
                unit.append(child(born, year))
                expected.append(
                    statutory_value(born, year) if region == "LONDON" else 0
                )
            units.append(unit)
        families.append((region, units))
    result, _ = simulate(year, families, [TOTAL])
    assert result[TOTAL] == pytest.approx(expected, abs=0.02)


def test_a_reform_for_a_year_covers_all_three_terms():
    """20 hours at age 1 in 2025-26: £11.54 x 38 x 20 = £8,770.40."""
    path = "gov.dfe.extended_childcare_entitlement.hours[1].amount"
    result, _ = simulate(
        2025,
        [("LONDON", [[PARENT, child(date(2024, 4, 6), 2025)]])],
        [TOTAL],
        reform={path: {"2025": 20}},
    )
    assert result[TOTAL][1] == pytest.approx(8_770.40, abs=0.01)


def test_a_reform_for_a_year_to_an_age_covers_its_spring_term_only():
    """A toddler born on 6 April 2024 is 1.9 in March 2026, after the last term
    of 2025-26 begins, so hours from that age give nothing. The same reform
    for 2026-27 leaves 2025-26 at £10,963.00."""
    path = "gov.dfe.extended_childcare_entitlement.hours[1].threshold"
    toddler = [("LONDON", [[PARENT, child(date(2024, 4, 6), 2025)]])]
    for reform_year, value in (("2025", 0), ("2026", 10_963.00)):
        result, _ = simulate(2025, toddler, [TOTAL], reform={path: {reform_year: 1.9}})
        assert result[TOTAL][1] == pytest.approx(value, abs=0.01)


def test_a_supplied_share_keeps_the_september_2017_hours():
    """Two thirds of a year at 30 hours: £5.88 x 38 x 30 x 2 / 3 = £4,468.80."""
    toddler = dict(child(date(2014, 1, 15), 2017), **{SHARE: 2 / 3})
    result, _ = simulate(2017, [("LONDON", [[PARENT, toddler]])], [TOTAL])
    assert result[TOTAL][1] == pytest.approx(4_468.80, abs=0.01)


def test_a_supplied_input_leaves_other_households_alone():
    """A toddler's £10,963.00 for 2025-26 is the same beside a household that
    supplies a yearly amount, and with the share the model works out supplied.
    A baby born on 1 November 2024 has two terms at 30 hours: £11.54 x 38 x 30
    x 2 / 3 = £8,770.40."""
    toddler, baby = child(date(2024, 4, 6), 2025), child(date(2024, 11, 1), 2025)
    other = dict(child(date(2021, 1, 15), 2025), universal_childcare_entitlement=3_000)
    result, _ = simulate(
        2025, [("LONDON", [[PARENT, toddler]]), ("LONDON", [[PARENT, other]])], [TOTAL]
    )
    assert result[TOTAL][1] == pytest.approx(10_963.00, abs=0.01)
    result, _ = simulate(
        2025,
        [
            ("LONDON", [[PARENT, dict(toddler, **{SHARE: 1})]]),
            ("LONDON", [[PARENT, dict(baby, **{SHARE: 2 / 3})]]),
        ],
        [TOTAL],
    )
    assert result[TOTAL] == pytest.approx([0, 10_963.00, 0, 8_770.40], abs=0.01)


def test_a_single_day_key_warns():
    path = "gov.dfe.extended_childcare_entitlement.hours[1].amount"
    with pytest.warns(UserWarning, match="once for each school term"):
        simulate(2025, [("LONDON", [[PARENT]])], [], reform={path: {"2025-01-01": 20}})


def test_hours_used_cap_each_term():
    """Using 20 hours in 2025-26: £11.54 x 38 x (15 + 20 + 20) / 3 =
    £8,039.53. Using none, nothing."""
    toddler = child(date(2024, 4, 6), 2025)
    result, _ = simulate(
        2025,
        [
            ("LONDON", [[PARENT, dict(toddler, max_free_entitlement_hours_used=20)]]),
            ("LONDON", [[PARENT, dict(toddler, max_free_entitlement_hours_used=0)]]),
        ],
        [TOTAL],
    )
    assert result[TOTAL] == pytest.approx([0, 8_039.53, 0, 0], abs=0.01)
