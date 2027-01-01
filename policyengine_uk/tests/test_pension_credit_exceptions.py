"""SI 2002/1792 regulation 18 and Schedule IIA."""

import pytest

from policyengine_uk.tests.test_pension_credit_unclaimed_state_pension import (
    person,
    simulate,
)


def test_tax_credit_closure():
    adult = person(100, pension_credit_protected_weeks=52)
    sim = simulate(2025, [("ENGLAND", [[adult, {"age": 5}]])])
    assert sim.calculate("guarantee_credit", 2025)[0] == pytest.approx(
        (227.10 + 67.42) * 52, abs=0.001
    )


def test_lump_sum_election():
    adult = person(
        220, age=77, date_of_birth=19491006, pension_credit_lump_sum_pension=5200
    )
    sim = simulate(2026, [("SCOTLAND", [[adult]])])
    assert sim.calculate("guarantee_credit", 2026)[0] == pytest.approx(
        (238 - 100) * 52, abs=0.001
    )


def test_child_abroad():
    child = {"age": 5, "is_blind": True, "pension_credit_child_lives_away": True}
    sim = simulate(2026, [("WALES", [[person(), child]])])
    assert sim.calculate("child_minimum_guarantee_addition", 2026)[0] == 0


@pytest.mark.parametrize("reverse", [False, True])
def test_responsibility_before_ranking(reverse):
    children = [
        {"age": 14, "is_blind": True, "pension_credit_child_lives_away": True},
        {"age": 11, "pension_credit_child_lives_away": False},
    ]
    if reverse:
        children.reverse()
    sim = simulate(
        2026,
        [
            ("ENGLAND", [[person(), *children]]),
            ("NORTHERN_IRELAND", [[person(), *children]]),
        ],
    )
    assert sim.calculate("child_minimum_guarantee_addition", 2026).tolist() == (
        pytest.approx([81.07 * 52, (81.07 + 69.98) * 52], abs=0.001)
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_election_and_protection_are_personal(reverse):
    adults = [
        person(
            220,
            79,
            pension_credit_lump_sum_pension=5200,
            pension_credit_protected_weeks=26,
        ),
        person(
            60, 70, pension_credit_lump_sum_pension=0, pension_credit_protected_weeks=0
        ),
    ]
    expected = [2600, 3120]
    if reverse:
        adults.reverse()
        expected.reverse()
    sim = simulate(2025, [("WALES", [adults]), ("SCOTLAND", [[person(100)]])])
    name = "pension_credit_unclaimed_state_pension_income"
    assert sim.calculate(name, 2025).tolist() == expected + [5200]
    for variable in (
        "pension_credit_protected_weeks",
        "pension_credit_lump_sum_pension",
    ):
        assert sim.calculate(variable, 2026).tolist() == [0, 0, 0]


# Reg 18(5A) starts at first entitlement, from 8 June 2024 at the
# earliest. Without an award length count all £100 * 52 in 2024-25.
@pytest.mark.parametrize("year,limit", [(2023, 0), (2024, 0), (2025, 52)])
def test_protected_weeks(year, limit):
    weeks = [-1, 0, 1, 42, 43, 44, 51, 52, 53]
    homes = [
        ("WALES", [[person(100, pension_credit_protected_weeks=w)]]) for w in weeks
    ]
    sim = simulate(year, homes)
    counted = sim.calculate("pension_credit_unclaimed_state_pension_income", year)
    assert counted.tolist() == pytest.approx(
        [100 * (52 - min(max(w, 0), limit)) for w in weeks], abs=0.001
    )


def test_election_cannot_increase_notional_pension():
    values = [-0.01, 0, 0.01, 5199.99, 5200, 5200.01]
    homes = [
        ("ENGLAND", [[person(100, 79, pension_credit_lump_sum_pension=v)]])
        for v in values
    ]
    sim = simulate(2026, homes)
    counted = sim.calculate("pension_credit_unclaimed_state_pension_income", 2026)
    assert counted.tolist() == pytest.approx(
        [5200, 5200, 0.01, 5199.99, 5200, 5200], abs=0.005
    )


def test_first_award_without_award_length():
    # Reg 18(5A) starts on the first award day. With no award length
    # the annual approximation retains (218.15 - weekly) * 52.
    weeks = (1, 26, 36, 37, 43)
    homes = [
        ("ENGLAND", [[person(rate, pension_credit_protected_weeks=w)]])
        for rate in (100, 50)
        for w in weeks
    ]
    sim = simulate(2024, homes)
    assert sim.calculate("guarantee_credit", 2024).tolist() == pytest.approx(
        [6143.8000] * len(weeks) + [8743.8000] * len(weeks), abs=0.001
    )


def test_short_absence_guidance():
    sim = simulate(2026, [("ENGLAND", [[person(), {"age": 7}]])])
    entry = sim.tax_benefit_system.get_variable("pension_credit_child_lives_away")
    assert "less than half of the year" in entry.documentation
    # Five weeks abroad, or nine for bereavement: leave the annual flag out.
    assert sim.calculate("child_minimum_guarantee_addition", 2026)[0] == pytest.approx(
        3638.9600, abs=0.001
    )
