"""Tax-Free Childcare opens and closes on a day for each child.

It opened, for a child "and any sibling" in the same household, on:
21 April 2017 if born from 1 September 2013 or disabled (SI 2017/578), 14 July
2017 if born from 1 April 2013 (SI 2017/750), 24 November 2017 if born from 24
November 2011 (SI 2017/1116), 15 January 2018 if born from 15 January 2009, and
14 February 2018 for everyone else (SI 2018/27).

A child qualifies until the last day of the week, which starts on Sunday, in
which falls the 1 September following the 11th birthday, or the 16th if
disabled (SI 2015/448 regs 2 and 5).

A child is disabled if any benefit that regulation 5(5) lists is paid for them,
or if they are certified as blind.

The top-up is 20% of the spending, up to £2,000 a year, or £4,000 for a
disabled child. The model spreads both evenly over the year.
"""

from datetime import date, timedelta

import numpy as np
import pytest

from policyengine_uk import Simulation

TFC = "tax_free_childcare"


def simulate(year, families, variables, reform=None, periods=None):
    """One simulation of many households: each is (region, benefit units), and
    a benefit unit is a list of people's inputs. ``periods`` has a number of
    eligible declaration periods for each household. Returns each variable's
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
                benunits[f"b{h}_{b}"][
                    "tax_free_childcare_eligible_declaration_periods"
                ] = {year: periods[h]}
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
    ("WALES", dict(armed_forces_independence_payment=10_000)),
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


def test_a_number_of_declaration_periods_cuts_the_year_once():
    """2026-27, £2,000 of childcare for each of two children: £400 over the
    year. One quarter is £100 for both, though the older stops on 5 September,
    after 153 days: it can fall before then. Two quarters are £200, but no
    more than those 153 days for the older: £167.67. Three, four and no entry
    are all £167.67 for the older."""
    unit = [
        PARENT,
        child(date(2015, 5, 5), 2026, 2_000),
        child(date(2020, 5, 5), 2026, 2_000),
    ]
    families = [("LONDON", [unit])] * 5
    result, _ = simulate(2026, families, [TFC], periods=[0, 1, 2, 3, 4])
    assert result[TFC].reshape(5, 3) == pytest.approx(
        np.array(
            [[0, 0, 0], [0, 100, 100], [0, 167.67, 200], [0, 167.67, 300]]
            + [[0, 167.67, 400]]
        ),
        abs=0.01,
    )
    no_entry, _ = simulate(2026, families[:1], [TFC])
    assert no_entry[TFC].tolist() == result[TFC][-3:].tolist()


def test_without_a_number_of_periods_the_quarters_change_nothing():
    """2026-27, no number entered and no child with a disability benefit: the
    amounts are those from before a number of quarters stopped cutting the year
    twice. A child who stops on 5 September 2026 gets 153 of 365 days of 20% of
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


def test_the_last_eligible_quarter_counts_in_full():
    """One quarter entered, £2,000 of childcare, so £100. For a child born on
    5 May 2015 it can be the one from 6 June to 5 September 2026, the day the
    child stops. For a child on Disability Living Allowance born on 5 May 2010
    the last September is also 2026, the one after the 16th birthday. A year
    later neither child has an eligible quarter, and an entry gives nothing."""
    eleven = child(date(2015, 5, 5), 2026, 2_000)
    sixteen = child(date(2010, 5, 5), 2026, 2_000, dla_sc_category="MIDDLE")
    homes = [("LONDON", [[PARENT, c]]) for c in (eleven, sixteen)]
    result, _ = simulate(2026, homes, [TFC], periods=[1, 1])
    assert result[TFC][1::2] == pytest.approx([100, 100], abs=0.01)
    twelve = child(date(2015, 5, 5), 2027, 2_000)
    seventeen = child(date(2010, 5, 5), 2027, 2_000, dla_sc_category="MIDDLE")
    homes = [("LONDON", [[PARENT, c]]) for c in (twelve, seventeen)]
    result, _ = simulate(2027, homes, [TFC], periods=[1, 1])
    assert result[TFC].tolist() == [0, 0, 0, 0]


def test_a_number_of_declaration_periods_shares_out_the_limit():
    """£40,000 of childcare for a child who stops on 5 September 2026: one
    quarter has a limit of £500, or £1,000 for a child of 16 on Personal
    Independence Payment. £10,000 reaches the limit exactly, and £9,000 stays
    below it: £450."""
    young, old = date(2015, 5, 5), date(2009, 10, 5)
    children = [child(young, 2026, x) for x in (40_000, 10_000, 9_000)]
    children.append(child(old, 2026, 40_000, pip_dl_category="STANDARD"))
    result, _ = simulate(
        2026, [("LONDON", [[PARENT, c]]) for c in children], [TFC], periods=[1] * 4
    )
    assert result[TFC][1::2] == pytest.approx([500, 500, 450, 1_000], abs=0.01)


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
        # A year of the top-up, 2,000, beats the award of 1,564.
        (None, 2_000, 0),
        ({2026: 4}, 2_000, 0),
        # One quarter, 500, does not, so the family keeps its Universal Credit.
        ({2026: 1}, 0, 1_564),
        # A number for another year says nothing about this one.
        ({2025: 1}, 2_000, 0),
    ],
)
def test_only_the_quarters_entered_are_weighed_against_universal_credit(
    entered, top_up, award
):
    """A child on Disability Living Allowance and a lone parent on 48,000."""
    result = lone_parent(48_000, entered, dla_sc_category="MIDDLE")
    assert result == pytest.approx([top_up, award], abs=0.5)


def test_one_quarter_entered_for_a_child_entered_as_disabled():
    """On 54,000 the award is 1,452.27 with the child entered as disabled. A
    whole year's top-up, 2,000, would beat it, but the family entered one
    quarter: 500."""
    result = lone_parent(
        54_000, {2026: 1}, dla_sc_category="MIDDLE", is_disabled_for_benefits=True
    )
    assert result == pytest.approx([0, 1_452.27], abs=0.01)
