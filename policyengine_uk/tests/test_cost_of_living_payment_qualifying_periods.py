"""Each 2023-24 means-tested Cost of Living Payment has its own qualifying day.

Section 1 of the Social Security (Additional Payments) Act 2023 pays £301 for
the first qualifying day, £300 for the second and £299 for the third. The days
are 25 February 2023 (SI 2023/361), 17 September 2023 (SI 2023/1017) and
12 December 2023 (SI 2023/1352). An award counts if it is paid in the month
ending with the day (sections 2 and 3), so the first goes by 2022-23 and the
other two by 2023-24.

The families here have one child of 8 and Child Tax Credit alone. By the rates
of SI 2002/2007 reg. 7 and SI 2002/2008 regs. 3, 7 and 9, the maximum is
£2,935 + £545 = £3,480 in 2022-23, reduced by 41% of pay over £17,005, and
£3,235 + £545 = £3,780 in 2023-24, reduced by 41% of pay over £18,725. An award
under £26 is not paid. So awards end at pay of about £25,429 in 2022-23 and
£27,881 in 2023-24. Rounding by the day moves those by less than £10.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

PAYMENT = "cost_of_living_means_tested_payment"
AMOUNT = "gov.treasury.cost_of_living_support.means_tested_households.amount"
FIRST = 301
LATER = 300 + 299


def years(before, now):
    """An input's entries, leaving out a year given as None."""
    return {
        year: value
        for year, value in ((2022, before), (2023, now))
        if value is not None
    }


def lone_parent(pay_before, pay_now, facts=(2023,), name="", parent=(), child=()):
    """A lone parent on Child Tax Credit, with pay for each year. ``facts`` are
    the years for which everything else is entered."""

    def fact(value):
        return {year: value for year in facts}

    return {
        "people": {
            f"parent{name}": {
                "age": {year: 35 + year - 2023 for year in facts},
                "employment_income": years(pay_before, pay_now),
                "child_tax_credit_reported": fact(1),
                **dict(parent),
            },
            f"child{name}": {
                "age": {year: 8 + year - 2023 for year in facts},
                **dict(child),
            },
        },
        "benunit": {
            "members": [f"parent{name}", f"child{name}"],
            "would_claim_uc": fact(False),
        },
    }


def simulate(*families, household=(), **options):
    people, benunits = {}, {}
    for index, family in enumerate(families):
        people.update(family["people"])
        benunits[f"family{index}"] = family["benunit"]
    return Simulation(
        situation={
            "people": people,
            "benunits": benunits,
            "households": {"home": {"members": list(people), **dict(household)}},
        },
        **options,
    )


def payment(simulation):
    return np.asarray(simulation.calculate(PAYMENT, 2023), dtype=float).tolist()


@pytest.mark.parametrize("facts", [(2023,), (2022, 2023)])
@pytest.mark.parametrize(
    "pay_before, pay_now, expected",
    [
        (24_000, 25_600, FIRST + LATER),
        (26_000, 26_000, LATER),
        (24_000, 29_000, FIRST),
        (0, 29_000, FIRST),
        (29_000, 29_000, 0),
    ],
)
def test_each_payment_goes_by_its_own_year(pay_before, pay_now, expected, facts):
    simulation = simulate(lone_parent(pay_before, pay_now, facts))
    assert payment(simulation) == [expected]
    # The award for 2023-24, which the later payments go by.
    award = simulation.calculate("child_tax_credit", 2023)[0]
    assert (award > 0) == (expected >= LATER)


@pytest.mark.parametrize("calculated_first", ["child_tax_credit", "universal_credit"])
def test_an_earlier_calculation_of_the_year_before_changes_nothing(calculated_first):
    simulation = simulate(lone_parent(24_000, 25_600))
    before = np.array(simulation.calculate(calculated_first, 2022))
    assert payment(simulation) == [FIRST + LATER]
    # The branch that fills the gaps leaves the simulation's own year alone.
    assert not any(name.startswith("year_before") for name in simulation.branches)
    np.testing.assert_array_equal(simulation.calculate(calculated_first, 2022), before)


@pytest.mark.parametrize(
    "pay, expected", [(25_600, FIRST + LATER), (26_000, FIRST + LATER), (29_000, 0)]
)
def test_one_year_of_entries_keeps_the_whole_payment(pay, expected):
    # The circumstances of 2022-23 aren't known.
    assert payment(simulate(lone_parent(None, pay))) == [expected]


@pytest.mark.parametrize(
    "pay_before, expected",
    [(None, FIRST + LATER), (24_000, FIRST + LATER), (26_000, LATER)],
)
@pytest.mark.parametrize(
    "born, age",
    [
        ({2023: 20150115}, {2023: 8}),
        ({2022: 20150115, 2023: 20150115}, {2022: 7, 2023: 8}),
        # The age entered for 2022 isn't the one the date gives.
        ({2023: 20150115}, {2022: 8, 2023: 8}),
        ({2022: 20150115}, {2022: 8, 2023: 8}),
    ],
)
def test_a_date_of_birth_never_stops_the_calculation(pay_before, expected, born, age):
    family = lone_parent(pay_before, 25_600, child={"date_of_birth": born, "age": age})
    simulation = simulate(family)
    assert payment(simulation) == [expected]
    assert np.isfinite(simulation.calculate("household_net_income", 2023)).all()


def test_a_child_born_during_2023_does_not_stop_the_calculation():
    # Born on 1 June 2023, so there is no age on 6 October 2022 to enter.
    family = lone_parent(
        24_000, 25_600, child={"age": {2023: 0}, "date_of_birth": {2023: 20230601}}
    )
    assert payment(simulate(family))[0] >= LATER


@pytest.mark.parametrize("entered", [{}, {"age": {2022: 74, 2023: 75}}])
def test_one_entry_for_the_year_before_does_not_blank_the_others(entered):
    # Pension Credit tops income up to £182.60 a week in 2022-23, £9,495 a
    # year, and £201.05 in 2023-24, £10,455 (SI 2002/1792 reg. 6(1)(b)).
    simulation = Simulation(
        situation={
            "people": {
                "pensioner": {
                    "age": {2023: 75},
                    "private_pension_income": {2022: 8_200, 2023: 9_000},
                    **entered,
                }
            },
            "benunits": {
                "unit": {"members": ["pensioner"], "would_claim_pc": {2023: True}}
            },
            "households": {"home": {"members": ["pensioner"]}},
        }
    )
    assert payment(simulation) == [FIRST + LATER]


@pytest.mark.parametrize(
    "extra",
    [
        {"household": {"rent": {2022: 6_000, 2023: 6_000}}},
        {"household": {"country": {2022: "WALES", 2023: "WALES"}}},
        {"parent": {"is_male": {2022: True, 2023: True}}},
        {"parent": {"savings_interest_income": {2022: 50, 2023: 50}}},
    ],
)
@pytest.mark.parametrize("pay, expected", [(25_600, FIRST + LATER), (29_000, 0)])
def test_pay_left_out_of_the_year_before_neither_ends_nor_makes_an_award(
    extra, pay, expected
):
    # Pay of £25,600 would end an award in 2022-23, and pay of £0 would make
    # one. Neither was entered for that year.
    family = lone_parent(None, pay, parent=extra.get("parent", {}))
    simulation = simulate(family, household=extra.get("household", {}))
    assert payment(simulation) == [expected]


def test_income_left_out_still_leaves_an_award_ruled_out():
    # Pay of £26,000 alone ends the 2022-23 award, whatever the interest was.
    family = lone_parent(26_000, 26_000, parent={"savings_interest_income": {2023: 50}})
    assert payment(simulate(family)) == [LATER]


@pytest.mark.parametrize("amount", [0, 200, 900, 1_000])
def test_a_reform_of_the_amount_scales_every_payment(amount):
    reform = {AMOUNT: {"2023": amount}}
    for pay_before, pay_now, share in [
        (24_000, 25_600, 1),
        (26_000, 26_000, LATER / 900),
        (24_000, 29_000, FIRST / 900),
        (29_000, 29_000, 0),
    ]:
        simulation = simulate(lone_parent(pay_before, pay_now), reform=reform)
        assert payment(simulation) == [pytest.approx(amount * share, abs=1e-3)]


@pytest.mark.parametrize(
    "award_before, award_now, expected",
    [(26, 0, FIRST), (10, 0, FIRST), (0, 26, LATER), (26, 26, 900), (0, 0, 0)],
)
@pytest.mark.parametrize("pay_before", [None, 60_000])
def test_entered_awards(award_before, award_now, expected, pay_before):
    # The 2023 Act sets no £26 minimum (section 3(1)), so £10 paid in the month
    # to 25 February 2023 counts.
    family = lone_parent(pay_before, 60_000, facts=(2022, 2023))
    family["benunit"]["child_tax_credit"] = years(award_before, award_now)
    if pay_before is None and award_before == 0 and award_now:
        # With no pay entered for 2022-23, the family may have had another award.
        assert payment(simulate(family))[0] >= LATER
        return
    assert payment(simulate(family)) == [expected]


def test_one_family_s_entry_does_not_move_another():
    # The second family is entered for 2023 alone. Core stores nil pay and an
    # age of 40 for its members in 2022, once the first family has entries.
    first = lone_parent(26_000, 26_000, facts=(2022, 2023))
    for pay, expected in [(25_600, FIRST + LATER), (60_000, 0)]:
        second = lone_parent(None, pay, name="_2")
        assert payment(simulate(first, second)) == [LATER, expected]
        assert payment(simulate(second, first)) == [expected, LATER]


def test_a_pay_rise_does_not_touch_the_payment_already_made():
    # A marginal rate sets the higher pay on a branch, for 2023 alone. Income
    # Tax and National Insurance take about a third of it.
    simulation = simulate(lone_parent(24_000, 35_000))
    assert payment(simulation) == [FIRST]
    rate = simulation.calculate("marginal_tax_rate", 2023)[0]
    assert 0.25 < rate < 0.40


def test_an_entry_set_on_a_built_simulation_covers_everybody():
    simulation = simulate(
        lone_parent(26_000, 26_000), lone_parent(None, 26_000, name="_2")
    )
    assert payment(simulation) == [LATER, FIRST + LATER]
    simulation.set_input(
        "employment_income_before_lsr", 2022, np.array([26_000, 0, 26_000, 0])
    )
    assert payment(simulation) == [LATER, LATER]
