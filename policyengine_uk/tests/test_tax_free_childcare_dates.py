"""Tax-Free Childcare opens and closes on a day for each child.

It opened, for a child "and any sibling" in the same household, on:
21 April 2017 if born from 1 September 2013 or disabled (SI 2017/578), 14 July
2017 if born from 1 April 2013 (SI 2017/750), 24 November 2017 if born from 24
November 2011 (SI 2017/1116), 15 January 2018 if born from 15 January 2009, and
14 February 2018 for everyone else (SI 2018/27).

A child qualifies until the last day of the week, which starts on Sunday, in
which falls the 1 September following the 11th birthday, or the 16th if
disabled (SI 2015/448 regs 2 and 5).

The top-up is 20% of the spending, up to £2,000 a year, or £4,000 for a
disabled child. The model spreads both evenly over the year.
"""

from datetime import date, timedelta

import numpy as np
import pytest

from policyengine_uk import Simulation

TFC = "tax_free_childcare"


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
            # Universal Credit would end Tax-Free Childcare, so no one claims it.
            benunits[f"b{h}_{b}"] = {
                "members": names,
                "would_claim_uc": {year: False},
            }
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
