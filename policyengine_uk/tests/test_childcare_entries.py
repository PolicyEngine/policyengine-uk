"""Working parent provision includes the base hours (2016 Act s.1(6))."""

from datetime import date, timedelta

import pytest

from policyengine_uk.tests.test_childcare_birthday_terms import E, T, U, W
from policyengine_uk.tests.test_working_parent_hours_by_term import (
    SHARE,
    child,
    simulate,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
PARENT = dict(age=35, is_parent=True, employment_income=40000)
QUALIFIES = "extended_childcare_entitlement_qualifying_child"


@pytest.mark.parametrize(
    "year,born,universal,extended",
    [
        # 190 hours per base term. Two at £8.28, then 380 at £5.88.
        (2024, date(2021, 11, 1), 1117.2000, 4263.6000),
        # One at £8.28, two at £5.88 with 190 universal hours each.
        (2024, date(2021, 4, 2), 2234.4000, 3807.6000),
        # 570 x £8.53 + 190 x £6.12 above universal.
        (2025, date(2022, 11, 1), 1162.8000, 6024.9000),
        # 760 x £8.90 + 190 x £6.61 above universal.
        (2026, date(2023, 9, 1), 1255.9000, 8019.9000),
        # SI 2017/785 begins in September, when reception starts.
        (2017, date(2013, 2, 15), 1117.2000, 0.0000),
    ],
)
def test_targeted_zero(year, born, universal, extended):
    entry = {**child(born, year), T: 0}
    result, _ = simulate(year, [("LONDON", [[PARENT, entry]])], [U, E, QUALIFIES])
    assert result[U][1] == pytest.approx(universal, abs=0.001)
    assert result[E][1] == pytest.approx(extended, abs=0.001)
    assert bool(result[QUALIFIES][1]) == (year != 2017)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "name", [U, T, W, SHARE, "early_years_term_share_before_school"]
)
def test_only_one_child_entered(name, reverse):
    native = child(date(2021, 11, 1), 2024)
    siblings = [{**native, name: 0}, native]
    if reverse:
        siblings.reverse()
    homes = [("LONDON", [[PARENT, *siblings]]), ("LONDON", [[PARENT, native]])]
    result, _ = simulate(2024, homes, [U, W, E])
    for key, amount in [(U, 1117.2000), (W, 5380.8000), (E, 4263.6000)]:
        assert result[key][[1 if reverse else 2, 4]] == pytest.approx(
            [amount, amount], abs=0.001
        )


@pytest.mark.parametrize("name", [U, T])
def test_deduct_once(name):
    # Replacing universal leaves 5380.80. Replacing targeted leaves
    # 5380.80 - 1117.20 after allocating the native spring base.
    balance = 5380.8000 if name == U else 4263.6000
    amounts = [0, 0.01]
    for limit in (1117.2000, 4263.6000, 5380.8000):
        amounts.extend([limit - 0.01, limit, limit + 0.01])
    native = child(date(2021, 11, 1), 2024)
    homes = [("LONDON", [[PARENT, {**native, name: x}]]) for x in amounts]
    result, _ = simulate(2024, homes, [name, W, E])
    assert result[name][1::2] == pytest.approx(amounts, abs=0.001)
    assert result[W][1::2] == pytest.approx([5380.8000] * len(amounts), abs=0.001)
    assert result[E][1::2] == pytest.approx(
        [max(balance - x, 0) for x in amounts], abs=0.001
    )


def test_term_edges_with_default_targeted_amount():
    # SI 2022/1134 reg 27 as amended, SI 2014/2147 reg 3.
    # Compare each birthday with the first day of each term.
    starts = [date(2026, 4, 1), date(2026, 9, 1), date(2027, 1, 1)]
    homes, expected = [], []
    for months in (9, 24, 36, 48):
        for start in starts:
            year, month = divmod(start.year * 12 + start.month - 1 - months, 12)
            for offset in (-1, 0, 1):
                born = date(year, month + 1, 1) + timedelta(days=offset)
                for defer in (False, True) if months == 48 else (False,):
                    entry = child(born, 2026)
                    entry.update({T: 0, "early_years_school_start_deferred": defer})
                    homes.append(("LONDON", [[PARENT, entry]]))
                    school = date(born.year + 4 + (born.month >= 9), 9, 1)
                    value = 0
                    for term in starts:
                        if not defer and term >= school:
                            continue
                        age = (term.year - born.year) * 12 + term.month - born.month
                        if age > 36:
                            value += 190 * 6.6100
                        elif age > 24:
                            value += 380 * 8.9000
                        elif age > 9:
                            value += 380 * 12.0400
                    expected.append(value)
    result, _ = simulate(2026, homes, [E])
    assert result[E][1::2] == pytest.approx(expected, abs=0.001)
