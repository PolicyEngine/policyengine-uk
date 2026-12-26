"""The Support for Mortgage Interest loan to the penny, over drawn debts.

The expected loan is worked out here in exact fractions, from the dates and
rates in DWP's timeline, for each qualifying benefit in each nation. Every
family appears with several insurance payments, from none to more than the loan.
Besides drawn debts there are the debts whose loan lies closest to half a penny,
where the least error in the arithmetic shows.
"""

import random
from datetime import date
from fractions import Fraction
from functools import cache

import numpy as np
import pytest

from policyengine_uk import Simulation

LOAN = "support_for_mortgage_interest_loan"
ELIGIBLE = "support_for_mortgage_interest_eligible"
YEARS = [2018, 2021, 2023, 2024, 2026]
REGIONS = ["SOUTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
BENEFITS = ["UC", "IS", "JSA", "ESA", "PC"]
RATES = [
    (date(2018, 4, 6), Fraction("0.0261")),
    (date(2021, 4, 12), Fraction("0.0209")),
    (date(2023, 5, 10), Fraction("0.0265")),
    (date(2023, 12, 11), Fraction("0.0316")),
    (date(2024, 9, 9), Fraction("0.0366")),
]
# From here one 32-bit number can stand for two whole numbers of pence.
STORED_TO_THE_PENNY = 131_072_00
CASES_EACH = 8
INSURANCE_LEVELS = 6


def expected_pence(year, family, debt, schedule=RATES):
    """The loan before insurance, in exact pence."""
    start, end = date(year, 4, 6), date(year + 1, 4, 6)
    days = (end - start).days
    benefit = family["benefit"]
    wait = {"UC": 9 if year < 2023 else 3, "PC": 0}.get(benefit, 9)
    first = max(Fraction(0), wait - family["months"]) / 12
    last = Fraction(1)
    if benefit == "ESA" and year == 2026:
        northern_ireland = family["region"] == "NORTHERN_IRELAND"
        abolition = date(2026, 10, 1) if northern_ireland else date(2026, 7, 1)
        last = Fraction((abolition - start).days, days)
    covered = min(debt, 200_000_00 if family["higher_limit"] else 100_000_00)
    taken_off = 0 if benefit == "UC" else family["non_dependants"]
    if benefit == "PC":
        taken_off += family["excess"]
    total = Fraction(0)
    for i, (day, rate) in enumerate(schedule):
        until = schedule[i + 1][0] if i + 1 < len(schedule) else end
        opens = Fraction((min(max(day, start), end) - start).days, days)
        closes = Fraction((min(max(until, start), end) - start).days, days)
        share = max(Fraction(0), min(closes, last) - max(opens, first))
        total += share * max(Fraction(0), covered * rate - taken_off)
    return total


def nearest(pence):
    return int(pence + Fraction(1, 2))


def lowest_debt(pence):
    """The lowest whole pence stored as the same 32-bit number of pounds."""
    stored = np.float32(pence / 100)
    while pence and np.float32((pence - 1) / 100) == stored:
        pence -= 1
    return pence


def draw(year):
    rng = random.Random(year)
    debts = [
        lambda: rng.randrange(1, 100_00),
        lambda: rng.randrange(1, STORED_TO_THE_PENNY),
        lambda: rng.randrange(STORED_TO_THE_PENNY, 200_000_00),
        lambda: rng.randrange(200_000_00, 500_000_00),
        lambda: rng.choice([100_000_00, 200_000_00]) + rng.randint(-1, 1),
    ]
    for region in REGIONS:
        for benefit in BENEFITS:
            for i in range(CASES_EACH):
                yield {
                    "region": region,
                    "benefit": benefit,
                    "debt": debts[i % len(debts)](),
                    "months": rng.choice(
                        [Fraction(0), Fraction(12), Fraction(rng.randrange(1200), 100)]
                    ),
                    "higher_limit": benefit == "UC" or rng.random() < 0.5,
                    "non_dependants": rng.choice([0, rng.randrange(20_00) * 52]),
                    "excess": rng.choice([0, 1, rng.randrange(30_00) * 52]),
                }


def benunit_inputs(family, insurance):
    benefit = family["benefit"]
    guarantee = 12_376_00
    return {
        "universal_credit": 4_000 if benefit == "UC" else 0,
        "is_uc_entitled": benefit == "UC",
        "uc_earned_income_before_work_allowance": 0,
        "income_support": 4_000 if benefit == "IS" else 0,
        "claimant_or_partner_jsa_income": 4_000 if benefit == "JSA" else 0,
        "claimant_or_partner_esa_income": 4_000 if benefit == "ESA" else 0,
        "pension_credit": 0,
        "meets_pension_credit_age_conditions": benefit == "PC",
        "would_claim_pc": benefit == "PC",
        "minimum_guarantee": guarantee / 100,
        "pension_credit_income": (guarantee + family["excess"]) / 100,
        "support_for_mortgage_interest_non_dependant_deductions": family[
            "non_dependants"
        ]
        / 100,
        "support_for_mortgage_interest_higher_limit_applies": family["higher_limit"],
        "support_for_mortgage_interest_months_on_benefit": float(family["months"]),
        "support_for_mortgage_interest_loan_capital": family["debt"] / 100,
        "support_for_mortgage_interest_insurance_payments": insurance / 100,
    }


@cache
def results(year):
    return calculate(year, list(draw(year)), RATES)


def calculate(year, families, schedule, reform=None):
    """Each family, and its loan in pence and eligibility at each insurance."""
    people, benunits, households, insurances = {}, {}, {}, []
    for f, family in enumerate(families):
        cover = nearest(expected_pence(year, family, family["debt"], schedule))
        levels = [0, cover // 3, max(0, cover - 1), cover, cover + 1, 2 * cover + 100]
        insurances.append(levels)
        for i, insurance in enumerate(levels):
            name = f"{f}_{i}"
            people[f"p{name}"] = {
                "age": {year: 75 if family["benefit"] == "PC" else 50}
            }
            benunits[f"b{name}"] = {
                "members": [f"p{name}"],
                **{k: {year: v} for k, v in benunit_inputs(family, insurance).items()},
            }
            households[f"h{name}"] = {
                "members": [f"p{name}"],
                "region": {year: family["region"]},
                "tenure_type": {year: "OWNED_WITH_MORTGAGE"},
            }
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )
    shape = (len(families), INSURANCE_LEVELS)
    loan = np.asarray(simulation.calculate(LOAN, year), dtype=np.float64)
    eligible = np.asarray(simulation.calculate(ELIGIBLE, year), dtype=bool)
    return families, insurances, loan.reshape(shape) * 100, eligible.reshape(shape)


@pytest.fixture(scope="module", autouse=True)
def release_results():
    yield
    results.cache_clear()


def check(year, families, insurances, loans, eligible, schedule):
    for family, levels, loan, offered in zip(families, insurances, loans, eligible):
        debt = lowest_debt(family["debt"])
        assert debt == family["debt"] or debt >= STORED_TO_THE_PENNY
        before_insurance = nearest(expected_pence(year, family, debt, schedule))
        entered = nearest(expected_pence(year, family, family["debt"], schedule))
        assert 0 <= entered - before_insurance <= 1
        # Reg. 14A leaves Pension Credit out.
        insurable = family["benefit"] != "PC"
        expected = [max(0, before_insurance - insurable * paid) for paid in levels]
        assert np.rint(loan).tolist() == expected, (family, levels)
        assert offered.tolist() == [pence >= 1 for pence in expected]


@pytest.mark.parametrize("year", YEARS)
def test_the_loan_is_right_to_the_penny(year):
    check(year, *results(year), RATES)


def closest_to_half_a_penny(year, benefit, months, schedule, each_side):
    """Debts below £131,072 whose loan is exactly half a penny over a whole
    number of pence, or the closest to it below and above."""
    family = {
        "region": "WALES",
        "benefit": benefit,
        "months": months,
        "higher_limit": True,
        "non_dependants": 0,
        "excess": 0,
    }
    per_penny = expected_pence(year, family, 1, schedule)
    p, q = per_penny.numerator, per_penny.denominator
    # Twice the loan is 2 x debt x p / q pence: compare its remainder with q.
    debts = np.arange(1, STORED_TO_THE_PENNY, dtype=np.int64)
    assert 2 * p * STORED_TO_THE_PENNY < 2**63
    distance = (2 * p * debts) % (2 * q) - q
    order = np.argsort(np.abs(distance), kind="stable")
    for side in (distance < 0, distance == 0, distance > 0):
        for debt in debts[order[side[order]]][:each_side]:
            yield {**family, "debt": int(debt)}


@pytest.mark.parametrize("year", YEARS)
def test_debts_whose_loan_is_closest_to_half_a_penny(year):
    families = [
        family
        for benefit, months in [("UC", 0), ("UC", 12), ("IS", 0), ("PC", 12)]
        for family in closest_to_half_a_penny(
            year, benefit, Fraction(months), RATES, each_side=8
        )
    ]
    check(year, *calculate(year, families, RATES), RATES)


def test_changes_of_rate_wait_and_months_served_within_a_reform():
    year = 2027
    rng = random.Random(year)
    schedule = [
        *RATES,
        (date(2027, 6, 17), Fraction("0.03795")),
        (date(2027, 11, 3), Fraction("0.041")),
        (date(2028, 2, 29), Fraction("0.0083")),
    ]
    rate = "gov.dwp.support_for_mortgage_interest.standard_interest_rate"
    reform = {
        rate: {
            f"{first}.{last}": float(value)
            for first, last, value in [
                ("2027-06-17", "2027-11-02", schedule[-3][1]),
                ("2027-11-03", "2028-02-28", schedule[-2][1]),
                ("2028-02-29", "2100-12-31", schedule[-1][1]),
            ]
        }
    }
    families = [family for family in draw(year) if family["benefit"] != "ESA"]
    families += [
        family
        for months in (0, Fraction(rng.randrange(300), 100))
        for family in closest_to_half_a_penny(
            year, "UC", Fraction(months), schedule, each_side=8
        )
    ]
    check(year, *calculate(year, families, schedule, reform), schedule)


def test_a_reform_can_lift_the_limit_on_the_debt():
    family = {
        "region": "WALES",
        "benefit": "UC",
        "debt": 500_000_00,
        "months": Fraction(12),
        "higher_limit": True,
        "non_dependants": 0,
        "excess": 0,
    }
    limit = "gov.dwp.support_for_mortgage_interest.capital_limit.higher"
    reform = {limit: {"2026-01-01.2100-12-31": np.inf}}
    _, _, loans, _ = calculate(2026, [family], RATES, reform)
    # 3.66% of £500,000.
    assert np.rint(loans[0, 0]) == 18_300_00


@pytest.mark.parametrize("year", YEARS)
def test_a_family_is_eligible_exactly_when_the_loan_is_a_penny_or_more(year):
    _, _, loans, eligible = results(year)
    assert (loans >= 0).all()
    assert (eligible == (np.rint(loans) >= 1)).all()
    assert eligible.any() and not eligible.all()


@pytest.mark.parametrize("year", YEARS)
def test_insurance_never_raises_the_loan_and_can_cover_all_of_it(year):
    families, _, loans, eligible = results(year)
    assert (np.diff(loans, axis=1) <= 0).all()
    insurable = np.array([family["benefit"] != "PC" for family in families])
    # Insurance equal to the loan on the debt entered, to the penny, or more.
    assert (loans[insurable, 3:] == 0).all()
    assert not eligible[insurable, 3:].any()
    assert (loans[~insurable] == loans[~insurable][:, :1]).all()
