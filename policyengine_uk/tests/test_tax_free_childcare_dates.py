"""Tax-Free Childcare opens and closes on a day for each child.

It opened, for a child "and any sibling" in the same household, on:
21 April 2017 if born from 1 September 2013 or disabled (SI 2017/578), 14 July
2017 if born from 1 April 2013 (SI 2017/750), 24 November 2017 if born from 24
November 2011 (SI 2017/1116), 15 January 2018 if born from 15 January 2009, and
14 February 2018 for everyone else (SI 2018/27).

A child qualifies until the last day of the week, which starts on Sunday, in
which falls the 1 September following the 11th birthday, or the 16th if
disabled (SI 2015/448 regs 2 and 5).

A child is disabled if any benefit that regulation 5(5) lists is paid for them
all year, or if they are certified as blind.

One to three declaration periods have no dates. A family that enters such a
number keeps the cautious reading: no benefit counts, and the number shares out
the child's own share of the year.

The top-up is 20% of the spending, up to £2,000 a year, or £4,000 for a
disabled child. The model spreads both evenly over the year.
"""

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from policyengine_uk import Simulation

TFC = "tax_free_childcare"


def simulate(year, families, variables, reform=None, periods=None):
    """One simulation of many households: each is (region, benefit units), and
    a benefit unit is a list of people's inputs. ``periods`` has a number of
    eligible declaration periods for each household, or a list with one for
    each benefit unit (None enters nothing). Returns each variable's
    values, and (household, benefit unit, person) for each person."""
    people, benunits, households, index = {}, {}, {}, []
    for h, (region, units) in enumerate(families):
        members = []
        for b, unit in enumerate(units):
            names = [f"p{h}_{b}_{i}" for i in range(len(unit))]
            for i, (name, inputs) in enumerate(zip(names, unit)):
                people[name] = {k: {year: v} for k, v in inputs.items()}
                index.append((h, b, i))
            # Universal Credit would end Tax-Free Childcare, so no one claims it.
            benunits[f"b{h}_{b}"] = {
                "members": names,
                "would_claim_uc": {year: False},
            }
            if periods is not None:
                entry = periods[h][b] if isinstance(periods[h], list) else periods[h]
                if entry is not None:
                    benunits[f"b{h}_{b}"][
                        "tax_free_childcare_eligible_declaration_periods"
                    ] = {year: entry}
            members += names
        households[f"h{h}"] = {"members": members, "region": {year: region}}
    situation = {"people": people, "benunits": benunits, "households": households}
    sim = Simulation(situation=situation, reform=reform)
    return {v: np.asarray(sim.calculate(v, year)) for v in variables}, index


NATIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
PARENT = dict(
    age=45, employment_income=60_000, is_parent=True, is_claimant_or_partner=True
)


def child(born, year, spending=6_000, **inputs):
    age = year - born.year - ((10, 6) < (born.month, born.day))
    return dict(
        age=age,
        date_of_birth=int(born.strftime("%Y%m%d")),
        childcare_expenses=spending,
        is_parent=False,
        is_claimant_or_partner=False,
        **inputs,
    )


def last_day(born, disabled):
    year = born.year + (16 if disabled else 11)
    # A birthday on 1 September is followed by the next year's.
    day = date(year + ((born.month, born.day) >= (9, 1)), 9, 1)
    while day.weekday() != 5:  # Saturday
        day += timedelta(days=1)
    return day


def opening_day(born, disabled):
    if born >= date(2013, 9, 1) or (
        disabled and last_day(born, True) >= date(2017, 4, 21)
    ):
        return date(2017, 4, 21)
    if born >= date(2013, 4, 1):
        return date(2017, 7, 14)
    if born >= date(2011, 11, 24):
        return date(2017, 11, 24)
    if born >= date(2009, 1, 15):
        return date(2018, 1, 15)
    return date(2018, 2, 14)


def open_days(born, disabled, opened, year):
    first = max(opened, date(year, 4, 6))
    # Spending on a child born into the open scheme all comes after the birth.
    if born >= opening_day(born, disabled):
        first = date(year, 4, 6)
    last = min(last_day(born, disabled), date(year + 1, 4, 5))
    return max((last - first).days + 1, 0)


def test_nothing_before_the_scheme_opened():
    """£6,000 of childcare for a child of 3 used to bring £1,200."""
    for year in (2015, 2016):
        result, _ = simulate(
            year, [("LONDON", [[PARENT, child(date(year - 3, 4, 6), year)]])], [TFC]
        )
        assert result[TFC].tolist() == [0, 0]


def test_the_last_september():
    """2026-27, a child born on 6 April 2015 is 11, and qualifies from 6 April
    to Saturday 5 September 2026: 153 days, £1,200 x 153 / 365 = £503.01. One
    born a year earlier stopped in September 2025, and one born a year later
    has the whole year."""
    result, _ = simulate(
        2026,
        [
            ("LONDON", [[PARENT, child(date(y, 4, 6), 2026)]])
            for y in (2014, 2015, 2016)
        ],
        [TFC],
    )
    assert result[TFC][1::2] == pytest.approx([0, 503.01, 1_200], abs=0.01)


def test_the_birthday_on_1_september():
    """Born on 31 August 2015, the 1 September after the 11th birthday is the
    next day, and the child stops on 5 September 2026. Born on 1 September
    2015, it is a year later, and the child has the whole year."""
    result, _ = simulate(
        2026,
        [
            ("LONDON", [[PARENT, child(born, 2026)]])
            for born in (date(2015, 8, 31), date(2015, 9, 1))
        ],
        [TFC],
    )
    assert result[TFC][1::2] == pytest.approx([503.01, 1_200], abs=0.01)


@pytest.mark.parametrize(
    "born, days",
    # Days from the opening day to 5 April 2018, both included.
    [
        (date(2013, 9, 1), 350),
        (date(2013, 8, 31), 266),
        (date(2013, 4, 1), 266),
        (date(2013, 3, 31), 133),
        (date(2011, 11, 24), 133),
        (date(2011, 11, 23), 81),
        (date(2009, 1, 15), 81),
        (date(2009, 1, 14), 51),
    ],
)
def test_the_opening_days_in_2017(born, days):
    result, _ = simulate(2017, [("LONDON", [[PARENT, child(born, 2017)]])], [TFC])
    assert result[TFC][1] == pytest.approx(1_200 * days / 365, abs=0.01)


def test_a_sibling_opens_on_the_younger_childs_day():
    """In 2017-18 a child of 8 shares the first day of a child of 2 in the same
    household, in the same family or another: 350 days, £1,150.68 each. In a
    household of their own the child of 8 has 81 days, £266.30."""
    old, young = child(date(2009, 4, 6), 2017), child(date(2015, 4, 6), 2017)
    result, _ = simulate(
        2017,
        [
            ("LONDON", [[PARENT, old, young]]),
            ("LONDON", [[PARENT, old], [PARENT, young]]),
            ("LONDON", [[PARENT, old]]),
        ],
        [TFC],
    )
    assert result[TFC] == pytest.approx(
        [0, 1_150.68, 1_150.68, 0, 1_150.68, 0, 1_150.68, 0, 266.30], abs=0.01
    )


def test_a_baby_opens_the_scheme_for_a_sibling_from_birth():
    """Born on 1 September 2017, a baby opens it for a child of 8 from then to
    5 April 2018: 217 days, £1,200 x 217 / 365 = £713.42. All the spending on
    the baby comes after the birth, so the baby has the full £1,200."""
    old, baby = child(date(2009, 4, 6), 2017), child(date(2017, 9, 1), 2017)
    result, _ = simulate(2017, [("LONDON", [[PARENT, old, baby]])], [TFC])
    assert result[TFC] == pytest.approx([0, 713.42, 1_200], abs=0.01)


def test_a_caller_can_still_say_that_a_child_qualifies():
    """The age flag set for a child in 2016-17, as for the trial that began in
    November 2016, pays the whole year as it did before."""
    toddler = child(date(2013, 4, 6), 2016, tax_free_childcare_child_age_eligible=True)
    parent = dict(PARENT, tax_free_childcare_child_age_eligible=False)
    result, _ = simulate(2016, [("LONDON", [[parent, toddler]])], [TFC])
    assert result[TFC] == pytest.approx([0, 1_200], abs=0.01)


def test_the_yearly_limit_is_shared_out_too():
    """£40,000 of childcare in 2026-27 for a child who stops on 5 September:
    £2,000 x 153 / 365 = £838.36, or £4,000 x 153 / 365 = £1,676.71 for a
    disabled child of 16."""
    result, _ = simulate(
        2026,
        [
            ("LONDON", [[PARENT, child(date(2015, 4, 6), 2026, 40_000)]]),
            (
                "LONDON",
                [[PARENT, child(date(2010, 4, 6), 2026, 40_000, is_blind=True)]],
            ),
        ],
        [TFC],
    )
    assert result[TFC] == pytest.approx([0, 838.36, 0, 1_676.71], abs=0.01)


@pytest.mark.parametrize("year", range(2015, 2027))
def test_random_households_match_the_calendar(year):
    rng = np.random.default_rng(year)
    families, expected = [], []
    days_in_year = (date(year + 1, 4, 6) - date(year, 4, 6)).days
    for h in range(60):
        units, children = [], []
        for _ in range(1 + h % 2):
            unit = [PARENT]
            expected.append(0)
            if rng.random() < 0.5:
                unit.append(dict(PARENT, age=40))
                expected.append(0)
            for _ in range(rng.integers(1, 4)):
                born = date(year, 9, 5) - timedelta(days=int(rng.integers(0, 6_500)))
                disabled = bool(rng.random() < 0.3)
                spending = int(rng.choice([0, -500, 6_000, 10_000, 20_000, 40_000]))
                unit.append(child(born, year, spending, is_blind=disabled))
                children.append((born, disabled, spending, len(expected)))
                expected.append(None)
            units.append(unit)
        opened = min(
            max(opening_day(born, disabled), born) for born, disabled, _, _ in children
        )
        for born, disabled, spending, position in children:
            share = open_days(born, disabled, opened, year) / days_in_year
            limit = 4_000 if disabled else 2_000
            expected[position] = min(max(spending, 0) * 0.2, limit) * share
        families.append((NATIONS[h % 4], units))
    result, _ = simulate(year, families, [TFC])
    assert result[TFC] == pytest.approx(expected, abs=0.02)


def test_a_reform_to_the_age_limit_moves_the_last_september():
    """An age limit of 13 ends the scheme in the September after the 12th
    birthday: a child born on 6 April 2014 has 153 days of 2026-27."""
    result, _ = simulate(
        2026,
        [("LONDON", [[PARENT, child(date(2014, 4, 6), 2026)]])],
        [TFC],
        reform={"gov.hmrc.tax_free_childcare.age.standard": {"2026": 13}},
    )
    assert result[TFC][1] == pytest.approx(503.01, abs=0.01)


LONG_BENEFITS = [
    ("LONDON", dict(dla_sc_category="MIDDLE")),
    ("WALES", dict(dla_sc_category="LOWER")),
    ("NORTHERN_IRELAND", dict(dla_m_category="LOWER")),
    # Legacy categories pay Child Disability Payment in Scotland by 2026.
    ("SCOTLAND", dict(dla_sc_category="LOWER")),
    ("SCOTLAND", dict(cdp_mobility_category="LOWER")),
]
FROM_16_BENEFITS = [
    ("LONDON", dict(pip_dl_category="STANDARD")),
    ("NORTHERN_IRELAND", dict(pip_m_category="STANDARD")),
    # 52 weeks at 194.60.
    ("WALES", dict(armed_forces_independence_payment=10_119.20)),
    # Adult Disability Payment.
    ("SCOTLAND", dict(adp_daily_living_category="STANDARD")),
    ("SCOTLAND", dict(adp_mobility_category="STANDARD")),
]


def test_a_benefit_for_the_child_moves_the_last_september():
    """2026-27, £3,650 of childcare, a top-up of £730 over the whole year. A
    child born on 5 May 2015 stops on 5 September 2026, after 153 days: £306.
    With a disability benefit paid for them they have the whole year. A child
    born on 5 October 2009 stops on that day with a disability benefit, and
    stopped in 2021 without one."""
    young = child(date(2015, 5, 5), 2026, 3_650)
    old = child(date(2009, 10, 5), 2026, 3_650)
    families = [("LONDON", [[PARENT, young]]), ("LONDON", [[PARENT, old]])]
    families += [(r, [[PARENT, {**young, **b}]]) for r, b in LONG_BENEFITS]
    families += [(r, [[PARENT, {**old, **b}]]) for r, b in FROM_16_BENEFITS]
    result, _ = simulate(2026, families, [TFC])
    assert result[TFC][1::2] == pytest.approx(
        [306, 0] + [730] * len(LONG_BENEFITS) + [306] * len(FROM_16_BENEFITS), abs=0.01
    )


def test_a_benefit_for_the_child_raises_the_limit():
    """£40,000 of childcare for a child of 5: £4,000 with Disability Living
    Allowance and £2,000 without. The benefit has to be paid for the child
    themselves: a parent's Personal Independence Payment or a brother's
    Disability Living Allowance does not count, nor does the lower rate of
    the mobility component for a child of 2: it is not paid before the age of 5."""
    five = child(date(2021, 2, 1), 2026, 40_000)
    two = child(date(2024, 2, 1), 2026, 40_000, dla_m_category="LOWER")
    on_dla = dict(five, dla_sc_category="LOWER")
    result, _ = simulate(
        2026,
        [
            ("LONDON", [[PARENT, five, on_dla]]),
            ("LONDON", [[dict(PARENT, pip_dl_category="ENHANCED"), five]]),
            ("LONDON", [[PARENT, two]]),
        ],
        [TFC],
    )
    assert result[TFC] == pytest.approx([0, 2_000, 4_000, 0, 2_000, 0, 2_000])


def test_the_birthday_on_1_september_of_a_child_on_a_benefit():
    """Born on 31 August 2009, a child on Disability Living Allowance stops on
    Saturday 6 September 2025, after 154 days of 2025-26: £1,200 x 154 / 365 =
    £506.30. Born on 1 September 2009, they have the whole year."""
    result, _ = simulate(
        2025,
        [
            ("LONDON", [[PARENT, child(born, 2025, dla_sc_category="HIGHER")]])
            for born in (date(2009, 8, 31), date(2009, 9, 1))
        ],
        [TFC],
    )
    assert result[TFC][1::2] == pytest.approx([506.30, 1_200], abs=0.01)


def test_a_benefit_for_the_child_opens_the_scheme_for_the_household():
    """2017-18: the scheme opened on 21 April 2017 for a child of 8 on
    Disability Living Allowance and for a sibling of 10, 350 days: £1,150.68
    each. Without the benefit it opened on 15 January 2018 for the younger, 81
    days: £266.30 each."""
    eight, ten = child(date(2009, 4, 6), 2017), child(date(2007, 4, 6), 2017)
    result, _ = simulate(
        2017,
        [
            ("LONDON", [[PARENT, dict(eight, dla_sc_category="MIDDLE"), ten]]),
            ("LONDON", [[PARENT, eight, ten]]),
        ],
        [TFC],
    )
    assert result[TFC] == pytest.approx(
        [0, 1_150.68, 1_150.68, 0, 266.30, 266.30], abs=0.01
    )


def test_a_number_of_declaration_periods_shares_out_the_childs_own_share():
    """2026-27, £2,000 of childcare for each of two children: £400 over the
    year. The older stops on 5 September, after 153 days: £167.67. The number
    does not say which periods they are, so each quarter is a quarter of the
    child's own amount. Four and no entry are the same."""
    unit = [
        PARENT,
        child(date(2015, 5, 5), 2026, 2_000),
        child(date(2020, 5, 5), 2026, 2_000),
    ]
    families = [("LONDON", [unit])] * 5
    result, _ = simulate(2026, families, [TFC], periods=[0, 1, 2, 3, 4])
    assert result[TFC].reshape(5, 3) == pytest.approx(
        np.outer([0, 1, 2, 3, 4], [0, 167.67 / 4, 100]), abs=0.01
    )
    no_entry, _ = simulate(2026, families[:1], [TFC])
    assert no_entry[TFC].tolist() == result[TFC][-3:].tolist()


def test_without_a_number_of_periods_the_quarters_change_nothing():
    """2026-27, no number entered and no child with a disability benefit: the
    amounts are those from before the benefits counted. A child who stops on 5 September 2026 gets 153 of 365 days of 20% of
    the spending, up to £2,000; a child who stays gets the whole year."""
    stops, stays = date(2015, 5, 5), date(2020, 5, 5)
    spending = [2_000, 6_000, 15_000]
    homes = [("LONDON", [[PARENT, child(stops, 2026, x)]]) for x in spending]
    homes += [("LONDON", [[PARENT, child(stays, 2026, x)]]) for x in spending]
    result, _ = simulate(2026, homes, [TFC])
    full = np.array([400, 1_200, 2_000])
    assert result[TFC][1::2] == pytest.approx(
        np.concatenate([full * 153 / 365, full]), abs=0.005
    )


def test_part_of_the_years_periods_with_a_benefit_for_the_child():
    """A child born on 5 May 2010 on Disability Living Allowance stops on 5
    September 2026: £2,000 of childcare brings £167.67. With one to three
    periods entered the benefit does not count, so the child stopped in 2021.
    Blindness, which has its own input, counts with any number."""
    on_dla = child(date(2010, 5, 5), 2026, 2_000, dla_sc_category="MIDDLE")
    blind = child(date(2010, 5, 5), 2026, 2_000, is_blind=True)
    homes = [("LONDON", [[PARENT, c]]) for c in [on_dla] * 5 + [blind] * 2]
    periods = [0, 1, 2, 3, 4, 1, 4]
    result, _ = simulate(2026, homes, [TFC], periods=periods)
    assert result[TFC][1::2] == pytest.approx(
        [0, 0, 0, 0, 167.67, 167.67 / 4, 167.67], abs=0.01
    )


def test_a_number_of_declaration_periods_shares_out_the_limit():
    """One quarter entered for a child who stops on 5 September 2026: the limit
    of £2,000 is £500 x 153 / 365 = £209.59. £40,000 and £10,000 of childcare
    reach it, and £9,000 stays below it: £188.63."""
    children = [child(date(2015, 5, 5), 2026, x) for x in (40_000, 10_000, 9_000)]
    result, _ = simulate(
        2026, [("LONDON", [[PARENT, c]]) for c in children], [TFC], periods=[1] * 3
    )
    assert result[TFC][1::2] == pytest.approx([209.59, 209.59, 188.63], abs=0.01)


def test_two_families_that_only_a_date_tells_apart():
    """2026-27, £20,000 of childcare. A child of 10 has 20 weeks of Disability
    Living Allowance at £76.70, £1,534, and the family one declaration period:
    £500 if the period ends before the award starts, £1,000 if it falls within
    it. A child of 11 without a benefit has one period: £500 if it ends on 5
    September, the child's last day, and less if it starts in August. Neither
    entry has a date, so both keep the lower amount, £500 and £209.59.

    With the whole year of periods the child of 10 has the £4,000 of a disabled
    child for 52 weeks at both highest rates, £10,119.20, and £2,000 for 20
    weeks."""
    parent = dict(PARENT, age=39, employment_income=35_000, hours_worked=1_900)
    ten = child(date(2016, 5, 5), 2026, 20_000)
    eleven = child(date(2015, 5, 5), 2026, 20_000)
    cases = [
        (ten, 1_534, 1, 500),
        (ten, 10_119.20, 1, 500),
        (ten, 1_534, 4, 2_000),
        (ten, 10_119.20, 4, 4_000),
        (eleven, 0, 1, 209.59),
        (eleven, 0, 4, 838.36),
        (eleven, 1_534, 4, 838.36),
        (eleven, 10_119.20, 4, 4_000),
    ]
    result, _ = simulate(
        2026,
        [("LONDON", [[parent, {**c, "dla": award}]]) for c, award, _, _ in cases],
        [TFC],
        periods=[number for _, _, number, _ in cases],
    )
    assert result[TFC][1::2] == pytest.approx([x for *_, x in cases], abs=0.01)


def test_two_families_in_one_home_of_whom_one_entered_a_number():
    """2017-18: a child of 8 on Disability Living Allowance and, in another
    family of the same home, a child of 10. The benefit opens the scheme on 21
    April for the family with the whole year, 350 days: £1,150.68. The family
    with one period has a quarter of the 81 days from 15 January: £66.58. Each
    gets that whichever of them entered the number. A family left out of a
    simulation in which another has an entry counts as 0."""
    eight = child(date(2009, 4, 6), 2017, dla_sc_category="MIDDLE")
    ten = child(date(2007, 4, 6), 2017)
    homes = [("LONDON", [[PARENT, eight], [PARENT, ten]])] * 4
    periods = [[1, 4], [4, 1], [4, 4], [4, None]]
    result, _ = simulate(2017, homes, [TFC], periods=periods)
    year, part = 1_150.68, 66.58
    assert result[TFC].reshape(4, 4)[:, [1, 3]] == pytest.approx(
        np.array([[part, year], [year, part], [year, year], [year, 0]]), abs=0.01
    )


# The weekly rates of 2026-27, lowest first: of each component, with the region
# in which a child gets the benefit and the names of the categories.
CARE, MOBILITY = ("LOWER", "MIDDLE", "HIGHER"), ("LOWER", "HIGHER")
ADULT = ("STANDARD", "ENHANCED")
AWARDS_2026 = [
    ("LONDON", "dla", "dla_sc", CARE, (30.30, 76.70, 114.60)),
    ("LONDON", "dla", "dla_m", MOBILITY, (30.30, 80.00)),
    ("WALES", "pip", "pip_dl", ADULT, (76.70, 114.60)),
    ("WALES", "pip", "pip_m", ADULT, (30.30, 80.00)),
    ("SCOTLAND", "child_disability_payment", "cdp_care", CARE, (30.30, 76.70, 114.60)),
    ("SCOTLAND", "child_disability_payment", "cdp_mobility", MOBILITY, (30.30, 80.00)),
    (
        "SCOTLAND",
        "adult_disability_payment",
        "adp_daily_living",
        ADULT,
        (76.70, 114.60),
    ),
    ("SCOTLAND", "adult_disability_payment", "adp_mobility", ADULT, (30.30, 80.00)),
]


def counts_as_disabled(year, children):
    """Whether each child, a (region, inputs) pair, has the limit of £4,000.
    Children with different inputs have a simulation each: in one, an amount
    entered for one child is 0 for the others."""
    five = child(date(year - 6, 10, 1), year, 40_000)
    counts = [None] * len(children)
    for names in {tuple(sorted(inputs)) for _, inputs in children}:
        rows = [i for i, (_, x) in enumerate(children) if tuple(sorted(x)) == names]
        homes = [(children[i][0], [[PARENT, {**five, **children[i][1]}]]) for i in rows]
        result, _ = simulate(year, homes, [TFC])
        for i, top_up in zip(rows, result[TFC][1::2]):
            assert top_up == pytest.approx(2_000) or top_up == pytest.approx(4_000)
            counts[i] = bool(top_up > 3_000)
    return counts


def test_an_amount_counts_from_52_weeks_at_the_highest_rate():
    """An amount entered for a component without a category counts for 52 weeks
    at its highest rate, 114.60 or 80.00, and an amount for the whole benefit for
    52 weeks at the highest rates together, 194.60. At a lower rate 52 weeks
    could also be a shorter award at a higher one, so they don't count."""
    children, expected = [], []
    for weeks in (5, 20, 26, 51, 52):
        for region, benefit, component, _, rates in AWARDS_2026:
            for rate in rates:
                children.append((region, {component: rate * weeks}))
                expected.append(weeks == 52 and rate == rates[-1])
                children.append((region, {benefit: rate * weeks}))
                expected.append(False)
        for region, name in (
            ("LONDON", "dla"),
            ("WALES", "pip"),
            ("SCOTLAND", "child_disability_payment"),
            ("SCOTLAND", "adult_disability_payment"),
            ("WALES", "armed_forces_independence_payment"),
        ):
            children.append((region, {name: 194.60 * weeks}))
            expected.append(weeks == 52)
    assert counts_as_disabled(2026, children) == expected


def test_a_category_counts_for_the_whole_year():
    """Each category counts by itself. An amount entered with it counts from 52
    weeks at the rate of the category."""
    children, expected = [], []
    for region, benefit, component, names, rates in AWARDS_2026:
        for name, rate in zip(names, rates):
            category = {f"{component}_category": name}
            if benefit == "adult_disability_payment":
                # The child is 5; the payment starts at 16 without this input.
                category["has_transferred_to_adp"] = True
            children.append((region, category))
            expected.append(True)
            for weeks in (5, 20, 26, 51, 52):
                children.append((region, {**category, component: rate * weeks}))
                expected.append(weeks == 52)
    assert counts_as_disabled(2026, children) == expected


def test_an_amount_within_a_pound_of_a_year():
    """52 weeks at £114.60 are £5,959.20, at £80.00 £4,160.00 and at £76.70
    £3,988.40. The amount can be a pound lower, but not more. A total entered
    with a category has to reach the rate of the category."""
    entries = [
        (dict(dla_sc=5_958.25), True),
        (dict(dla_sc=5_958.15), False),
        (dict(dla_sc=6_100), True),
        (dict(dla=10_118.25), True),
        (dict(dla=10_118.15), False),
        (dict(dla=5_959.20), False),
        (dict(dla=3_988.40), False),
        (dict(dla=3_988, dla_sc_category="MIDDLE"), True),
        (dict(dla=3_987.35, dla_sc_category="MIDDLE"), False),
        (dict(dla=1_534, dla_sc_category="MIDDLE"), False),
        (dict(dla=3_988.40, dla_sc_category="HIGHER"), False),
        # The mobility component is paid all year.
        (dict(dla_sc=1_534, dla_m_category="HIGHER"), True),
        # 20 weeks of care and 30 of mobility: more than a year at £76.70.
        (dict(dla_sc=1_534, dla_m=2_500, dla_sc_category="MIDDLE"), False),
    ]
    children = [("LONDON", entry) for entry, _ in entries]
    assert counts_as_disabled(2026, children) == [counts for _, counts in entries]


@pytest.mark.parametrize("year", [2018, 2021, 2024, 2026, 2030])
def test_no_award_for_part_of_a_year_counts(year):
    """Benefits can be paid by the day, at a seventh of the weekly rate (SI
    2013/380 reg. 50). Up to 363 days at any rate or pair of rates, from the
    model's own amounts, do not count when entered as an amount."""
    benefits = {
        ("LONDON", "dla", "dla_sc", "dla_m"): (("NONE", *CARE), ("NONE", *MOBILITY)),
        ("WALES", "pip", "pip_dl", "pip_m"): (("NONE", *ADULT), ("NONE", *ADULT)),
    }
    for (region, total, first, second), (firsts, seconds) in benefits.items():
        five = child(date(year - 6, 10, 1), year, 40_000)
        awards = [
            {f"{first}_category": x, f"{second}_category": y}
            for x in firsts
            for y in seconds
        ][1:]
        homes = [(region, [[PARENT, {**five, **award}]]) for award in awards]
        result, _ = simulate(year, homes, [TFC, total, first, second])
        assert result[TFC][1::2] == pytest.approx(4_000)
        children = []
        for name in (total, first, second):
            for pay in np.unique(result[name][1::2].astype(float)):
                if pay > 0:
                    days = (7, 96, 137, 138, 144, 182, 253, 272, 288, 350, 363)
                    children += [(region, {name: pay * d / 364}) for d in days]
        assert not any(counts_as_disabled(year, children))


FROZEN = Path(__file__).parent / "fixtures" / "tax_free_childcare_quarters.json"


@pytest.mark.parametrize("year", [2017, 2022, 2023, 2026])
def test_one_to_three_periods_change_nothing(year):
    """200 drawn families, 50 in each year, with one, two and three periods:
    the top-up, the Childcare Grant and the choice between Universal Credit
    and Tax-Free Childcare are those of commit 3099b82e23, before a disability
    benefit counted. The file holds its results. No entry and four periods
    give the same as each other, except that a student with no entry keeps the
    grant where only a benefit would open the scheme."""
    frozen = json.loads(FROZEN.read_text())[str(year)]
    for number in (1, 2, 3):
        assert drawn_families(year, number) == pytest.approx(
            np.array(frozen[str(number)]), abs=0.02
        )
    four, none = drawn_families(year, 4), drawn_families(year, None)
    differ = (four != none).any(axis=1)
    student = np.arange(len(four)) % 5 == 0
    assert not differ[~student].any()
    assert (none[differ, 1] > four[differ, 1]).all()


def drawn_families(year, number):
    """Each drawn family's top-up, Childcare Grant and choice."""
    rng = np.random.default_rng(year)
    people, benunits, households = {}, {}, {}
    for h in range(50):
        student = h % 5 == 0
        pay = int(rng.choice([14_000, 30_000, 42_000, 48_000, 54_000, 70_000]))
        members = {
            f"parent{h}": dict(
                PARENT,
                age=39,
                employment_income=14_000 if student else pay,
                hours_worked=1_900,
                childcare_grant_full_time_student=student,
                childcare_grant_student_finance_eligible=student,
            )
        }
        for i in range(rng.integers(1, 3)):
            born = date(year, 4, 5) - timedelta(days=int(rng.integers(400, 6_200)))
            award = [{}, dict(dla_sc_category="MIDDLE"), dict(pip=1_500)]
            award += [dict(is_disabled_for_benefits=True)]
            members[f"child{h}_{i}"] = child(
                born,
                year,
                int(rng.choice([3_000, 10_000, 20_000])),
                **award[rng.integers(0, 4)],
            )
        for name, inputs in members.items():
            people[name] = {k: {year: v} for k, v in inputs.items()}
        benunits[f"family{h}"] = {
            "members": list(members),
            "would_claim_uc": {year: not student and bool(rng.random() < 0.6)},
        }
        if student:
            for element in ("uc_childcare_element", "WTC_childcare_element"):
                benunits[f"family{h}"][element] = {year: 0}
        if number is not None:
            benunits[f"family{h}"][
                "tax_free_childcare_eligible_declaration_periods"
            ] = {year: number}
        region = "LONDON" if student else NATIONS[h % 4]
        households[f"home{h}"] = {"members": list(members), "region": {year: region}}
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    names = (
        TFC,
        "childcare_grant",
        "forgoes_universal_credit_for_tax_free_childcare",
    )
    return np.column_stack(
        [np.asarray(simulation.calculate(x, year, map_to="benunit")) for x in names]
    )


def lone_parent(pay, entered, **disability):
    """The top-up and Universal Credit in 2026-27 of a lone parent in London
    who claims Universal Credit, with 10,000 of childcare for a child of 13 and
    the number of quarters entered for each year in ``entered``."""
    people = {
        "parent": {
            "age": {2026: 39},
            "employment_income": {2026: pay},
            "hours_worked": {2026: 1_900},
            "is_parent": {2026: True},
            "is_claimant_or_partner": {2026: True},
        },
        "child": {
            name: {2026: value}
            for name, value in child(
                date(2013, 5, 5), 2026, 10_000, **disability
            ).items()
        },
    }
    family = {"members": list(people)}
    if entered is not None:
        family["tax_free_childcare_eligible_declaration_periods"] = entered
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {"family": family},
            "households": {
                "home": {"members": list(people), "region": {2026: "LONDON"}}
            },
        }
    )
    return [simulation.calculate(x, 2026).sum() for x in (TFC, "universal_credit")]


# Childcare Payments Act 2014 s. 11 is a condition for making a declaration: no
# Universal Credit in an assessment period that contains the day of the
# declaration or overlaps the entitlement period. So an award and a top-up can
# follow each other within a year. The model gives the year to one of them.
@pytest.mark.parametrize(
    "entered, top_up, award",
    [
        # The award, 1,563.58 and the lower disabled child amount of
        # 12 x 164.79 = 1,977.48, beats a year of the top-up, 2,000.
        (None, 0, 3_541.06),
        ({2026: 4}, 0, 3_541.06),
        # With part of the year's periods the benefit does not count, for the
        # award or for the top-up.
        ({2026: 1}, 0, 1_563.58),
        ({2026: 3}, 0, 1_563.58),
        # With none there is no top-up to weigh.
        ({2026: 0}, 0, 3_541.06),
        # A number for another year says nothing about this one.
        ({2025: 1}, 0, 3_541.06),
    ],
)
def test_the_quarters_entered_and_universal_credit(entered, top_up, award):
    """A child on Disability Living Allowance and a lone parent on 48,000."""
    result = lone_parent(48_000, entered, dla_sc_category="MIDDLE")
    assert result == pytest.approx([top_up, award], abs=0.01)


@pytest.mark.parametrize(
    "entered, top_up, award",
    [
        (None, 2_000, 0),
        ({2026: 4}, 2_000, 0),
        ({2026: 1}, 0, 0),
        ({2026: 0}, 0, 1_452.27),
    ],
)
def test_the_top_up_beats_an_award_with_the_disabled_child_amount(
    entered, top_up, award
):
    """On 54,000 the award with the amount is 1,452.27, less than a year of the
    top-up. Without it there is no award."""
    result = lone_parent(54_000, entered, dla_sc_category="MIDDLE")
    assert result == pytest.approx([top_up, award], abs=0.01)


@pytest.mark.parametrize(
    "entered, top_up, award", [(1, 500, 0), (0, 0, 1_452.27), (4, 2_000, 0)]
)
def test_the_choice_for_a_child_entered_as_disabled(entered, top_up, award):
    """On 54,000 the award is 1,452.27 with the child entered as disabled. A
    whole year's top-up, 2,000, beats it. A family with one period, 500, is
    still weighed on the whole year. One with none keeps its award."""
    result = lone_parent(
        54_000,
        {2026: entered},
        dla_sc_category="MIDDLE",
        is_disabled_for_benefits=True,
    )
    assert result == pytest.approx([top_up, award], abs=0.01)
