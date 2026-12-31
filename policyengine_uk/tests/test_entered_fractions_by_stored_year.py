"""Precision records follow the period stored by Core (#3673)."""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.periods import period

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.system import system
from policyengine_uk.utils.entered_fractions import entered_in_fractions

PAY = "employment_income_before_lsr"
YEAR = "month:2026-01:12"


@pytest.mark.parametrize("when", [2026, YEAR])
def test_marriage_allowance_at_the_savings_boundary(when):
    # £50,770 less £12,570 leaves £38,200. At the limit, £500 savings
    # at nil leaves £37,700 at 20%, less £252. Above it, £500 each of
    # savings and dividends at nil leaves just over £37,200 at 20%.
    people, units, homes = {}, {}, {}
    for i, pay in enumerate((40_199.99, 40_200, 40_200.001, 40_200.01)):
        earner, spouse = f"e{i}", f"s{i}"
        members = [earner, spouse]
        people[earner] = {
            "age": {2026: 40},
            "employment_income": {when: pay},
            "savings_interest_income": {2026: 9_000},
            "dividend_income": {2026: 1_570},
        }
        people[spouse] = {"age": {2026: 38}}
        units[f"b{i}"] = {"members": members, "is_married": {2026: True}}
        homes[f"h{i}"] = {"members": members, "region": {2026: "LONDON"}}
    sim = Simulation(situation=dict(people=people, benunits=units, households=homes))
    reduction = sim.calculate("marriage_allowance_tax_reduction", 2026)[::2]
    tax = sim.calculate("income_tax", 2026)[::2]
    assert tax == pytest.approx([7_288, 7_288, 7_440, 7_440], abs=0.001)
    assert reduction == pytest.approx([252, 252, 0, 0], abs=0.001)


def savers_tax(homes, when=2026):
    """Income tax of married London savers whose spouses have no income."""
    people, units, places = {}, {}, {}
    for i, (pay, interest, dividends) in enumerate(homes):
        members = [f"e{i}", f"s{i}"]
        people[f"e{i}"] = {
            "age": {2026: 40},
            "employment_income": {when: pay},
            "savings_interest_income": {when: interest},
            "dividend_income": {when: dividends},
        }
        people[f"s{i}"] = {"age": {2026: 38}}
        units[f"b{i}"] = {"members": members, "is_married": {2026: True}}
        places[f"h{i}"] = {"members": members, "region": {2026: "LONDON"}}
    sim = Simulation(situation=dict(people=people, benunits=units, households=places))
    return sim.calculate("income_tax", 2026)[::2]


@pytest.mark.parametrize("when", [2026, YEAR])
def test_part_of_a_penny_below_the_limit(when):
    # The deductions leave £500 of interest at nil and no dividends. The rest
    # up to £37,700 is taxed at 20%, less £252 (ITA 2007 ss 10, 12B, 25, 55B).
    homes = [
        (42_760.01, 8_002.085, 0),  # £38,192.095: £37,692.095 of pay
        (41_190.01, 8_002.085, 1_570),
        (40_190, 9_000.001, 1_570),  # £38,190.001
        (41_190.02, 8_002.07, 1_570.005),
        # Exactly £38,200, with fractions that add up to nothing.
        (40_200, 8_999.995, 1_570.005),
        (40_200.001, 8_999.999, 1_570),
        # Half a penny over: £500 each of interest and dividends at nil.
        (41_197.92, 8_002.085, 1_570),
        # float32 holds £40,200.375 exactly: £38,199.997, below the limit.
        # The whole pence next to it give £38,200.002, above.
        (40_200.375, 8_999.622, 1_570),
        (40_200.38, 8_999.622, 1_570),
    ]
    expected = [7_286.4190, 7_286.4190, 7_286.0002, 7_286.4190, 7_288, 7_288, 7_440.001]
    expected += [7_287.9994, 7_440.0004]
    assert savers_tax(homes, when) == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("fraction", ["interest", "dividends"])
def test_joint_savings_across_the_band(fraction):
    # Half of an odd number of pence, as on a joint account. Taxable income of
    # £37,700 to £38,200 keeps the reduction, and half a penny more loses it.
    random = np.random.default_rng(3673)
    homes, expected = [], []
    for i in range(400):
        interest = int(random.integers(50_100, 1_100_000))
        dividends = int(random.integers(50_000, 150_000))
        taxable = int(random.integers(3_770_100, 3_819_900))
        over = i % 4 == 0
        if over:
            taxable = 3_820_000
        pay = taxable + 1_257_000 - interest - dividends
        half = [0.5 * (fraction == name) for name in ("interest", "dividends")]
        homes.append(
            (pay / 100, (interest + half[0]) / 100, (dividends + half[1]) / 100)
        )
        nil = 100_000 if over else 50_000
        expected.append(0.2 * (taxable + 0.5 - nil) / 100 - 252 * (not over))
    assert savers_tax(homes) == pytest.approx(expected, abs=0.002)


def test_overwrite_in_a_branch_leaves_the_original_and_omitted_row_alone():
    sim = Simulation(situation={"people": {"a": {PAY: {YEAR: 40_200.001}}, "b": {}}})
    branch = sim.get_branch("overwrite")
    branch.set_input(PAY, 2026, np.array([40_200, 40_200.001]))
    for case, expected in [(branch, [False, True]), (sim, [True, False])]:
        assert (
            entered_in_fractions(case.persons, PAY, period(2026)).tolist() == expected
        )


@pytest.mark.parametrize("when", ["2026-02", "year:2026:2"])
def test_other_periods_do_not_mark_the_calendar_year(when):
    sim = Simulation(situation={"people": {"a": {PAY: {when: 40_200.001}}}})
    assert not entered_in_fractions(sim.persons, PAY, period(2026)).any()


def test_a_dataset_marks_the_fraction_without_its_amount():
    # Projected amounts are seldom in whole pence, so a survey has a mark for
    # nearly every input and year. One byte each fits into memory, eight don't.
    data = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [0, 1],
                "person_benunit_id": [0, 1],
                "person_household_id": [0, 1],
                "age": [40, 40],
                "employment_income": [40_200.001, 40_200.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [0, 1]}),
        household=pd.DataFrame(
            {
                "household_id": [0, 1],
                "household_weight": [1.0, 1.0],
                "region": ["LONDON"] * 2,
                "tenure_type": ["OWNED_OUTRIGHT"] * 2,
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
            }
        ),
        fiscal_year=2026,
    )
    sim = Microsimulation(dataset=extend_single_year_dataset(data, system.parameters))
    marks = sim._entered_fractions
    assert marks and {lost.dtype for lost in marks.values()} == {np.dtype(bool)}
    assert entered_in_fractions(sim.persons, PAY, period(2026)).tolist() == [
        True,
        False,
    ]
    assert np.isfinite(sim.calculate("income_tax", 2026)).all()


def test_childcare_keeps_the_entered_penny_for_the_stored_year():
    # £149,999.99 is held as £149,999.984375. Only the first row needs repair.
    sim = Simulation(
        situation={
            "people": {
                "a": {PAY: {"month:2020-01:12": 149_999.99}},
                "b": {PAY: {2020: 150_000}},
            }
        }
    )
    assert sim._childcare_pennies[PAY, period(2020)] == {0: 149_999.99}


def test_last_non_null_entry_for_the_same_year_wins():
    sim = Simulation(
        situation={
            "people": {
                "a": {PAY: {2026: 40_200.001, YEAR: 40_200}},
                "b": {PAY: {YEAR: 40_200.001, 2026: None}},
                "c": {PAY: {2026: 149_999.99, YEAR: 150_000}},
            }
        }
    )
    marks = entered_in_fractions(sim.persons, PAY, period(2026))
    assert marks.tolist() == [False, True, False]
    assert (PAY, period(2026)) not in sim._childcare_pennies


@pytest.mark.parametrize("when", [2020, "month:2020-01:12"])
def test_critical_worker_income_without_the_extra_pay(when):
    from policyengine_uk.tests.test_childcare_critical_worker_income_limit import (
        HOURS,
        TOP_UP,
        adult,
        child,
    )

    # Without extra pay, £100,000 qualifies for 3 x £500 and £100,000.01
    # does not. For hours, £20,000.01 is mainly (over half of) £40,000.01.
    # Two terms of 15 hours x 38 weeks x £5.88 / 3 are worth £2,234.40.
    cases = [(140_000.01, 40_000.01), (149_999.99, 49_999.98), (140_000.01, 20_000.01)]
    people, units, homes = {}, {}, {}
    for i, (pay, extra) in enumerate(cases):
        members = [f"worker{i}", f"child{i}"]
        for name, facts in zip(members, (adult(pay, extra), child())):
            people[name] = {key: {2020: value} for key, value in facts.items()}
        people[members[0]]["employment_income"] = {when: pay}
        units[f"b{i}"] = {"members": members}
        homes[f"h{i}"] = {"members": members, "region": {2020: "LONDON"}}
    sim = Simulation(situation=dict(people=people, benunits=units, households=homes))

    def total(variable):
        return sim.calculate(variable, 2020, map_to="benunit")

    assert total(TOP_UP) == pytest.approx([1_500, 0, 0], abs=0.001)
    assert total(HOURS) == pytest.approx([2_234.40] * 3, abs=0.001)
