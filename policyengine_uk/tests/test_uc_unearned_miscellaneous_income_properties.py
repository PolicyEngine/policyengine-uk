"""Unearned miscellaneous income in Universal Credit, to the penny.

miscellaneous_income is one amount, and three inputs say which parts of it are
unearned (overseas pensions, trusts and royalties). Inputs are stored in single
precision, so amounts that agree in pence can differ as stored, and amounts a
penny apart can look closer than a penny. The tests draw amounts in whole
pence, work out what is left in earnings in whole pence, and check that:

- the unearned part is the sum of the parts, up to the whole, and a single
  penny outside the parts stays in earnings;
- the tax an employer reports replaces the model's estimate exactly when
  nothing taxable is left in earnings beside the pay, including where the
  trading allowance of £1,000 covers the rest or leaves a penny of it;
- the unearned part never moves the pay, even by a fraction of a penny, so a
  person on the benefit cap's exact earnings limit stays on it;
- with no part entered, the report is used only where the stored taxable
  miscellaneous income is exactly zero, as before the inputs existed.
"""

import numpy as np
import pytest
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.utils.uc_income_tax import uc_payroll_report
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._earnings import (
    working_age_earnings,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026
N = 4_000
PARTS = [
    "miscellaneous_income_from_overseas_pensions",
    "miscellaneous_income_from_trusts",
    "miscellaneous_income_from_royalties",
]
ALLOWANCE = 100_000  # pence
PAY = 1_560_000
REPORTED_TAX = 90_000
# 8% of the pay above 52 weeks at £241.73, which is £12,569.96: £242.4032.
NATIONAL_INSURANCE = 24_240.32


def simulation(year=YEAR, **pence):
    count = len(next(iter(pence.values())))
    sim = Simulation(
        situation={
            "people": {f"p{i}": {"age": {year: 40}} for i in range(count)},
            "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(count)},
            "households": {
                f"h{i}": {"members": [f"p{i}"], "country": {year: "ENGLAND"}}
                for i in range(count)
            },
        }
    )
    for name, amount in pence.items():
        sim.set_input(name, year, np.asarray(amount) / 100)
    return sim


def in_pence(sim, name, year=YEAR):
    return np.round(sim.calculate(name, year).astype(float) * 100).astype(int)


def uses_report(sim, year=YEAR):
    when = period(year)
    parameters = sim.tax_benefit_system.get_parameters_at_instant
    return uc_payroll_report(sim.persons, when, lambda p: parameters(p.start))[1]


def drawn_parts(rng, whole, short):
    """Three parts that add up to ``whole`` less ``short``, none negative."""
    total = np.maximum(0, whole - short)
    first = np.round(rng.random(len(whole)) * total).astype(int)
    second = np.round(rng.random(len(whole)) * (total - first)).astype(int)
    first = np.where(rng.random(len(whole)) < 0.3, 0, first)
    return first, second, total - first - second


@pytest.mark.parametrize("largest", [200, 150_000, 6_500_000])
def test_a_penny_outside_the_parts_is_earnings(largest):
    rng = np.random.default_rng(largest)
    whole = rng.integers(1, largest, N)
    parts = drawn_parts(rng, whole, rng.integers(-3, 4, N))
    sim = simulation(miscellaneous_income=whole, **dict(zip(PARTS, parts)))
    expected = np.minimum(sum(parts), whole)
    unearned = in_pence(sim, "uc_unearned_miscellaneous_income")
    assert (unearned == expected).all()
    # Nothing is left in earnings where the parts make up the whole.
    earned = sim.calculate("uc_individual_earned_income_before_mif", YEAR)
    assert ((earned == 0) == (whole == expected)).all()


def test_a_report_is_used_exactly_when_no_other_taxable_earnings_are_left():
    rng = np.random.default_rng(1961)
    unearned = rng.integers(1, 1_500_000, N)
    # Odd jobs near the £1,000 trading allowance, and a few pence of other
    # earnings that the allowance does not cover.
    odd_jobs = np.where(
        rng.random(N) < 0.7,
        ALLOWANCE + rng.integers(-3, 4, N),
        rng.integers(0, ALLOWANCE, N),
    )
    other = np.where(rng.random(N) < 0.6, 0, rng.integers(1, 4, N))
    whole = unearned + odd_jobs + other
    parts = drawn_parts(rng, unearned, np.zeros(N, dtype=int))
    sim = simulation(
        employment_income=np.full(N, PAY),
        employment_income_tax_paid=np.full(N, REPORTED_TAX),
        miscellaneous_income=whole,
        income_not_otherwise_charged=odd_jobs,
        **dict(zip(PARTS, parts)),
    )
    assert (in_pence(sim, "uc_unearned_miscellaneous_income") == unearned).all()
    taxable_rest = other + np.maximum(0, odd_jobs - ALLOWANCE)
    used = uses_report(sim)
    assert 0.2 < used.mean() < 0.8
    assert (used == (taxable_rest == 0)).all()
    # The estimate is 20% of the pay and the taxable rest above £12,570.
    estimate = 0.2 * (PAY + taxable_rest - 1_257_000)
    tax = np.where(taxable_rest == 0, REPORTED_TAX, estimate)
    expected = PAY + odd_jobs + other - tax - NATIONAL_INSURANCE
    earned = sim.calculate("uc_individual_earned_income_before_mif", YEAR)
    assert earned.astype(float) * 100 == pytest.approx(expected, abs=0.7)


@pytest.mark.parametrize("entered", [False, True])
def test_with_no_part_a_report_needs_exactly_no_taxable_miscellaneous_income(entered):
    rng = np.random.default_rng(1000)
    trade = rng.integers(0, ALLOWANCE + 1, N)
    odd_jobs = np.maximum(0, ALLOWANCE - trade + rng.integers(-2, 3, N))
    parts = {name: np.zeros(N) for name in PARTS} if entered else {}
    sim = simulation(
        employment_income=np.full(N, PAY),
        employment_income_tax_paid=np.full(N, REPORTED_TAX),
        self_employment_income=trade,
        miscellaneous_income=odd_jobs,
        income_not_otherwise_charged=odd_jobs,
        **parts,
    )
    taxable = sim.calculate("taxable_miscellaneous_income", YEAR)
    assert (uses_report(sim) == (taxable == 0)).all()


def test_amounts_carried_to_a_later_year_still_make_up_the_whole():
    rng = np.random.default_rng(2024)
    whole = rng.integers(1, 3_000_000, N)
    parts = drawn_parts(rng, whole, np.zeros(N, dtype=int))
    sim = simulation(2024, miscellaneous_income=whole, **dict(zip(PARTS, parts)))
    unearned = sim.calculate("uc_unearned_miscellaneous_income", YEAR)
    assert (unearned == sim.calculate("miscellaneous_income", YEAR)).all()
    assert (unearned > sim.calculate("miscellaneous_income", 2024)).all()


# The benefit cap's exception in 2026-27: 12 x £881 of net earnings.
CAP_EARNINGS_LIMIT = 1_057_200


@pytest.mark.parametrize(
    "country", ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
)
def test_unearned_parts_leave_earnings_exactly_as_they_were(country):
    rng = np.random.default_rng(3570)
    pay = np.where(
        rng.random(N) < 0.5, CAP_EARNINGS_LIMIT, rng.integers(0, 6_000_000, N)
    )
    royalties = rng.integers(1, 3_000_000, N)
    # Odd jobs beside them for a third of the people.
    odd_jobs = np.where(rng.random(N) < 0.33, rng.integers(1, 300_000, N), 0)
    earned = {}
    for unearned in (0, 1):
        sim = simulation(
            employment_income=pay,
            miscellaneous_income=odd_jobs + unearned * royalties,
            miscellaneous_income_from_royalties=unearned * royalties,
        )
        sim.set_input("country", YEAR, np.full(N, country))
        earned[unearned] = sim.calculate("uc_individual_earned_income_before_mif", YEAR)
    # With no tax or contributions on earnings the two are equal as stored.
    # Above that the tax estimate itself is rounded in storage.
    below_allowance = pay + odd_jobs < 1_256_000
    assert below_allowance.sum() > 1_000
    assert (earned[0][below_allowance] == earned[1][below_allowance]).all()
    assert earned[1].astype(float) == pytest.approx(earned[0].astype(float), abs=0.01)


def test_unearned_parts_leave_scottish_council_tax_reduction_earnings_alone():
    rng = np.random.default_rng(249)
    pay = rng.integers(1, 1_250_000, N)
    royalties = rng.integers(1, 3_000_000, N)
    sim = simulation(
        employment_income=pay,
        miscellaneous_income=royalties,
        miscellaneous_income_from_royalties=royalties,
    )
    sim.set_input("country", YEAR, np.full(N, "SCOTLAND"))
    sim.set_input(
        "council_tax_reduction_working_age_has_universal_credit", YEAR, np.full(N, True)
    )
    parameters = sim.tax_benefit_system.get_parameters_at_instant
    net, _ = working_age_earnings(
        sim.persons, period(YEAR), lambda p: parameters(p.start)
    )
    # Pay below the personal allowance bears no tax or contributions.
    assert (net == (pay / 100).astype(np.float32)).all()


# Maximum amount 424.90 x 12 + 303.94 x 3 x 12 + 20,000 of housing costs =
# £36,040.64: the two-child limit has ended. Pay is above the work allowance of £427 x 12 =
# £5,124 by £5,448, which takes off 55%: £2,996.40. That leaves £33,044.24
# before the royalties come off in full.
@pytest.mark.parametrize("royalties", [581_203, 581_204, 581_205, 1, 1_000_001])
def test_royalties_do_not_take_a_worker_off_the_cap_exception(royalties):
    sim = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {YEAR: 35},
                    "employment_income": {YEAR: CAP_EARNINGS_LIMIT / 100},
                    "miscellaneous_income": {YEAR: royalties / 100},
                    "miscellaneous_income_from_royalties": {YEAR: royalties / 100},
                },
                **{f"child_{age}": {"age": {YEAR: age}} for age in (5, 7, 8)},
            },
            "benunits": {
                "family": {
                    "members": ["parent", "child_5", "child_7", "child_8"],
                    "would_claim_uc": {YEAR: True},
                    "claims_all_entitled_benefits": {YEAR: True},
                    "uc_housing_costs_element": {YEAR: 20_000},
                    "uc_deduction_rate": {YEAR: 0},
                }
            },
            "households": {
                "home": {
                    "members": ["parent", "child_5", "child_7", "child_8"],
                    "country": {YEAR: "ENGLAND"},
                    "region": {YEAR: "SOUTH_EAST"},
                    "savings": {YEAR: 0},
                }
            },
        }
    )
    earned = sim.calculate("uc_individual_earned_income_before_mif", YEAR)
    assert earned[0] == CAP_EARNINGS_LIMIT / 100
    assert sim.calculate("benefit_cap_reduction", YEAR).sum() == 0
    award = sim.calculate("universal_credit", YEAR).sum()
    assert award == pytest.approx(33_044.24 - royalties / 100, abs=0.005)
