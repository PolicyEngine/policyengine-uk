"""A supplied universal or targeted amount comes off a child's working parent
hours, and changes neither the hours nor the terms (Childcare Act 2016 s.1(6),
SI 2022/1134 regs 27 and 44).

The expected amounts are worked out here from the calendar: three terms of
38/3 weeks, the hours the law gives in each, and the year's rate at the child's
age. A supplied amount falls equally in the terms the child is old enough for
those hours and not at school: universal hours from the term after the third
birthday, targeted ones from the term after the second until then (SI 2014/2147
reg 3; DfE guidance A1.4). Before 2024-25 the model uses the 2024-25 rates.
"""

from datetime import date

import numpy as np
import pytest

from policyengine_uk.tests.test_working_parent_hours_by_term import (
    NATIONS,
    PARENT,
    RATES,
    SHARE,
    TOP_UP,
    TOTAL,
    child,
    reaches,
    simulate,
    statutory_hours,
)

UNIVERSAL = "universal_childcare_entitlement"
TARGETED = "targeted_childcare_entitlement"
QUALIFYING = "extended_childcare_entitlement_qualifying_child"
ELIGIBLE = "extended_childcare_entitlement_eligible"
FAMILY = "extended_childcare_entitlement"
RECEIVING = [f"is_child_receiving_{k}_childcare" for k in ("universal", "targeted")]
EVERYTHING = [UNIVERSAL, TARGETED, TOP_UP, FAMILY, QUALIFYING, ELIGIBLE, *RECEIVING]
# Low pay, for a family with a right to the targeted hours through Universal
# Credit.
LOW_PAID = dict(PARENT, employment_income=12_000)
WELL_PAID = dict(PARENT, employment_income=40_000)


def one_child(born, year, parent=WELL_PAID, region="LONDON", **supplied):
    return region, [[parent, dict(child(born, year), **supplied)]]


def by_law(born, year, targeted=0.0, universal=None, hours=30):
    """The universal amount and the working parent hours above both, with the
    amounts supplied; the model's own universal amount if none is."""
    under_two, two, three = RATES[max(year, 2024)]
    second, third = reaches(born, 24), reaches(born, 36)
    school = date(born.year + 4 + (born.month >= 9), 9, 1)
    working, in_targeted, in_universal = [], [], []
    for start in (date(year, 4, 1), date(year, 9, 1), date(year + 1, 1, 1)):
        rate = three if third < start else two if second < start else under_two
        working.append(min(statutory_hours(born, start), hours) * 38 / 3 * rate)
        in_targeted.append(second < start <= third and start < school)
        in_universal.append(third < start < school)
    if universal is None:
        universal = sum(in_universal) * min(hours, 15) * 38 / 3 * three

    def spread(amount, terms):
        weights = terms if any(terms) else working
        return [amount * w / (sum(weights) or 1) for w in weights]

    top_up = sum(
        max(w - t - u, 0)
        for w, t, u in zip(
            working, spread(targeted, in_targeted), spread(universal, in_universal)
        )
    )
    return universal, top_up


@pytest.mark.parametrize(
    "born, year, universal, top_up",
    [
        # 2 in summer and autumn, 2 x 15 x 38/3 x £8.28 = £3,146.40, and 3 in
        # spring, 30 x 38/3 x £5.88 = £2,234.40, half of it universal.
        (date(2021, 11, 1), 2024, 1_117.20, 4_263.60),
        # 3 from the autumn: £1,573.20 + 2 x £1,117.20 above the universal.
        (date(2021, 4, 2), 2024, 2_234.40, 3_807.60),
        (date(2022, 11, 1), 2025, 1_162.80, 6_024.90),
        # 2 terms at 30 hours and £12.04 before 2 and one at £8.90, unmoved.
        (date(2024, 11, 1), 2026, 0, 12_532.40),
        (date(2023, 9, 1), 2026, 1_255.90, 8_019.90),
    ],
)
def test_a_supplied_zero_changes_nothing(born, year, universal, top_up):
    """A family on £40,000 has no right to the targeted hours, so entering zero
    for them leaves every amount and flag as it was."""
    assert by_law(born, year) == pytest.approx((universal, top_up), abs=0.01)
    without, _ = simulate(year, [one_child(born, year)], EVERYTHING)
    result, _ = simulate(year, [one_child(born, year, **{TARGETED: 0})], EVERYTHING)
    assert result[UNIVERSAL][1] == pytest.approx(universal, abs=0.01)
    assert result[TOP_UP][1] == pytest.approx(top_up, abs=0.01)
    for name in EVERYTHING:
        assert np.array_equal(result[name], without[name]), name


@pytest.mark.parametrize(
    "born, year, supplied, top_up",
    [
        # Targeted in summer and autumn: £3,146.40 - £1,000 + £1,117.20.
        (date(2021, 11, 1), 2024, {TARGETED: 1_000}, 3_263.60),
        # Targeted in the summer term of 2023 only, before working parents of
        # 2-year-olds had hours, so it takes nothing off the later terms.
        (date(2020, 7, 1), 2023, {TARGETED: 1_000}, 2_234.40),
        # A child of 1 until November has targeted hours in spring only:
        # £2,192.60 + £4,385.20 + (£3,241.40 - £1,000).
        (date(2023, 11, 1), 2025, {TARGETED: 1_000}, 8_819.20),
        # Up to all of the spring term's £3,241.40, and no more than that.
        (date(2023, 11, 1), 2025, {TARGETED: 3_241.39}, 6_577.81),
        (date(2023, 11, 1), 2025, {TARGETED: 3_241.40}, 6_577.80),
        (date(2023, 11, 1), 2025, {TARGETED: 3_241.41}, 6_577.80),
        # Universal in spring only: £3,146.40 + (£2,234.40 - £500).
        (date(2021, 11, 1), 2024, {UNIVERSAL: 500}, 4_880.80),
        # None: all 30 hours of the spring term are working parent hours.
        (date(2021, 11, 1), 2024, {UNIVERSAL: 0}, 5_380.80),
        # Universal hours all year in 2017-18, when the working parent hours
        # began in September: £4,468.80 less two thirds of £3,000.
        (date(2014, 1, 15), 2017, {UNIVERSAL: 3_000}, 2_468.80),
        # Both: £3,146.40 - £1,000 + £2,234.40 - £500.
        (date(2021, 11, 1), 2024, {TARGETED: 1_000, UNIVERSAL: 500}, 3_880.80),
        # A child of 1 all year has no targeted term: £10,963.00 - £1,000.
        (date(2024, 4, 6), 2025, {TARGETED: 1_000}, 9_963.00),
    ],
)
def test_a_supplied_amount_comes_off_its_own_terms(born, year, supplied, top_up):
    amounts = {k.split("_")[0]: v for k, v in supplied.items()}
    assert by_law(born, year, **amounts)[1] == pytest.approx(top_up, abs=0.01)
    result, _ = simulate(year, [one_child(born, year, **supplied)], [TOP_UP])
    assert result[TOP_UP][1] == pytest.approx(top_up, abs=0.01)


def random_families(rng, year):
    """Sixty homes in the four nations, a third with a second family: one to
    three children each, low and higher pay, some using few hours."""
    homes, births = [], []
    for h in range(60):
        units = []
        for _ in range(1 + (h % 3 == 0)):
            unit = [[LOW_PAID, WELL_PAID][rng.integers(2)]]
            births.append(None)
            hours = float(rng.choice([30, 30, 20, 10]))
            for _ in range(rng.integers(1, 4)):
                edge = rng.random() < 0.4
                month = int(rng.choice([1, 4, 9]) if edge else rng.integers(1, 13))
                day = int(rng.integers(1, 3) if edge else rng.integers(1, 29))
                born = date(year - int(rng.integers(0, 5)), month, day)
                unit.append(
                    dict(child(born, year), max_free_entitlement_hours_used=hours)
                )
                births.append((born, hours))
            units.append(unit)
        homes.append((NATIONS[h % 4] if h % 5 == 0 else "LONDON", units))
    return homes, births


def with_inputs(homes, **values):
    """The same homes, with a value for each person of each variable."""
    out, i = [], 0
    for region, units in homes:
        new_units = []
        for unit in units:
            new = []
            for person in unit:
                new.append(dict(person, **{k: float(v[i]) for k, v in values.items()}))
                i += 1
            new_units.append(new)
        out.append((region, new_units))
    return out


@pytest.mark.parametrize("year", [2017, 2018, 2020, 2023, 2024, 2025, 2026])
def test_supplying_the_models_own_amounts_changes_nothing(year):
    homes, _ = random_families(np.random.default_rng(year), year)
    own, _ = simulate(year, homes, EVERYTHING)
    for names in ([TARGETED], [UNIVERSAL], [TARGETED, UNIVERSAL]):
        supplied = with_inputs(homes, **{name: own[name] for name in names})
        result, _ = simulate(year, supplied, EVERYTHING)
        for name in EVERYTHING:
            assert result[name] == pytest.approx(own[name], abs=0.006), (names, name)


@pytest.mark.parametrize("year", range(2016, 2027))
def test_random_supplied_amounts_match_the_calendar(year):
    rng = np.random.default_rng(100 + year)
    homes, births = random_families(rng, year)
    count = len(births)
    targeted = np.round(rng.uniform(0, 4_000, count) * (rng.random(count) < 0.6), 2)
    universal = np.round(rng.uniform(0, 5_000, count) * (rng.random(count) < 0.6), 2)
    regions = [region for region, units in homes for unit in units for person in unit]
    for supplied in ({TARGETED: targeted}, {TARGETED: targeted, UNIVERSAL: universal}):
        expected = [
            0
            if birth is None or region != "LONDON"
            else by_law(
                birth[0],
                year,
                targeted=targeted[i],
                universal=universal[i] if UNIVERSAL in supplied else None,
                hours=birth[1],
            )[1]
            for i, (birth, region) in enumerate(zip(births, regions))
        ]
        result, _ = simulate(year, with_inputs(homes, **supplied), [TOP_UP])
        assert result[TOP_UP] == pytest.approx(expected, abs=0.02)


@pytest.mark.parametrize(
    "born, deferred, year, qualifies, top_up",
    [
        # At school from September 2017, when the hours began.
        (date(2013, 2, 15), False, 2017, False, 0),
        (date(2013, 8, 31), False, 2017, False, 0),
        # Born a day later, or held back a year: two terms, £2,234.40.
        (date(2013, 9, 1), False, 2017, True, 2_234.40),
        (date(2013, 8, 31), True, 2017, True, 2_234.40),
        # In 2018-19 a child starting school keeps the summer term, £1,117.20.
        (date(2014, 8, 31), False, 2018, True, 1_117.20),
    ],
)
@pytest.mark.parametrize("supplied", [{}, {TARGETED: 0}])
def test_a_qualifying_child_has_a_term_with_hours_before_school(
    born, deferred, year, qualifies, top_up, supplied
):
    home = one_child(born, year, early_years_school_start_deferred=deferred, **supplied)
    result, _ = simulate(year, [home], [QUALIFYING, ELIGIBLE, TOP_UP])
    assert list(result[QUALIFYING]) == [False, qualifies]
    assert list(result[ELIGIBLE]) == [qualifies]
    assert result[TOP_UP] == pytest.approx([0, top_up], abs=0.01)


def test_a_supplied_share_keeps_the_yearly_calculation():
    """A share names no terms, so it takes the average of the terms' 15, 15 and 30
    hours, at the rate for a child of 2 in October 2024. Half a year, with nothing
    targeted: £8.28 x 38 x 20 / 2 = £3,146.40, as before."""
    home = one_child(date(2021, 11, 1), 2024, **{SHARE: 0.5, TARGETED: 0})
    result, _ = simulate(2024, [home], [TOTAL, TOP_UP])
    assert result[TOTAL][1] == pytest.approx(3_146.40, abs=0.01)
    assert result[TOP_UP][1] == pytest.approx(3_146.40, abs=0.01)


def test_one_familys_supplied_amount_leaves_the_neighbours_alone():
    neighbour = one_child(date(2021, 11, 1), 2024)
    other = one_child(date(2022, 1, 10), 2024, parent=LOW_PAID, **{TARGETED: 2_000})
    alone, _ = simulate(2024, [neighbour], [UNIVERSAL, TOP_UP, *RECEIVING])
    beside, _ = simulate(2024, [neighbour, other], [UNIVERSAL, TOP_UP, *RECEIVING])
    for name, values in alone.items():
        assert np.array_equal(beside[name][:2], values), name
