"""Tax credit rounding against exact arithmetic, for each year from 2015-16.

The statutory steps (SI 2002/2008 regs 7(3), 8(3) and 9, and SI 2002/2005 reg.
15(1)) are worked here in fractions of a penny, and compared with the model for
drawn maximum rates, incomes and childcare charges. Households with amounts
worked by hand are in tax_credits_rounding.yaml.
"""

from fractions import Fraction
from math import ceil, floor

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

YEARS = range(2015, 2025)
FAMILIES = 60
LEAP = {2015, 2019, 2023}  # 29 February 2016, 2020 and 2024
SHARE = Fraction(41, 100)
COVERAGE = Fraction(70, 100)


@pytest.fixture(scope="module")
def parameters():
    return CountryTaxBenefitSystem().parameters


def days(year):
    return 366 if year in LEAP else 365


def pence(amount):
    return round(Fraction(str(round(float(amount), 2))) * 100)


def element(annual_pence, year):
    return ceil(Fraction(annual_pence, days(year))) * days(year)


def simulate(year, families):
    """One simulation of many households. Each family is (people, benunit)."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, (people, benunit) in enumerate(families):
        names = [f"p{i}_{j}" for j in range(len(people))]
        for name, person in zip(names, people):
            situation["people"][name] = {k: {year: v} for k, v in person.items()}
        situation["benunits"][f"b{i}"] = {
            "members": names,
            "would_claim_uc": {year: False},
            **{k: {year: v} for k, v in benunit.items()},
        }
        situation["households"][f"h{i}"] = {"members": names}
    return Simulation(situation=situation)


def exact_award(wtc, ctc, income, lower, higher):
    """WTC and CTC in pence after the income test and the £26 minimum."""
    first = floor(SHARE * max(0, income - lower))
    wtc_left = max(0, wtc - first)
    threshold = higher
    if wtc:
        # The lowest income in whole pence that leaves no Working Tax Credit.
        threshold = max(higher, lower + ceil(wtc / SHARE))
    ctc_left = max(0, ctc - floor(SHARE * max(0, income - threshold)))
    if wtc_left + ctc_left < 26_00:
        return 0, 0
    return wtc_left, ctc_left


@pytest.mark.parametrize("year", YEARS)
def test_award(year, parameters):
    rng = np.random.default_rng(year)
    p = parameters(f"{year}-01-01").gov.dwp.tax_credits
    lower = pence(p.means_test.income_threshold)
    higher = pence(p.means_test.income_threshold_CTC_only)
    families, expected = [], []
    for i in range(FAMILIES):
        wtc = int(rng.integers(1, 9_000_00)) * (i % 3 != 0)
        ctc = int(rng.integers(1, 9_000_00)) * (i % 3 != 1)
        # Half the incomes leave an award within 50p of the £26 minimum.
        start = max(higher, lower + ceil(wtc / SHARE)) if ctc else lower
        last = start + ceil((ctc or wtc) / SHARE)
        if i % 2:
            income = last - 63_41 + int(rng.integers(-122, 123))
        else:
            income = int(rng.integers(0, last + 1_000_00))
        income = max(0, income)
        families.append(
            (
                [
                    {
                        "age": 35,
                        "child_tax_credit_reported": 1_000,
                        "working_tax_credit_reported": 1_000,
                        "weekly_hours": 30,
                    },
                    {"age": 5},
                ],
                {
                    "WTC_maximum_rate": wtc / 100,
                    "CTC_maximum_rate": ctc / 100,
                    "tax_credits_applicable_income": income / 100,
                },
            )
        )
        expected.append(exact_award(wtc, ctc, income, lower, higher))
    simulation = simulate(year, families)
    wtc = [pence(x) for x in simulation.calculate("working_tax_credit", year)]
    ctc = [pence(x) for x in simulation.calculate("child_tax_credit", year)]
    assert list(zip(wtc, ctc)) == expected
    # The draws reach both sides of the minimum.
    assert (0, 0) in expected and any(0 < sum(x) < 27_00 for x in expected)


@pytest.mark.parametrize("year", YEARS)
def test_elements(year, parameters):
    p = parameters(f"{year}-01-01").gov.dwp.tax_credits
    wtc, ctc = p.working_tax_credit.elements, p.child_tax_credit.elements
    disabled = {"is_disabled_for_benefits": True}
    severe = {**disabled, "is_severely_disabled_for_benefits": True}
    adult = {
        "age": 35,
        "weekly_hours": 30,
        "child_tax_credit_reported": 1_000,
        "working_tax_credit_reported": 1_000,
    }
    simulation = simulate(
        year,
        [
            ([{**adult, **severe}, {"age": 12}], {}),
            ([{**adult, **severe}, {"age": 12, **disabled}], {}),
            ([{**adult, **severe}, {"age": 12, **severe}], {}),
        ],
    )

    def rate(*amounts):
        return element(sum(pence(x) for x in amounts), year)

    worker = sum(
        rate(x)
        for x in (
            wtc.basic,
            wtc.lone_parent,
            wtc.worker,
            wtc.disabled,
            wtc.severely_disabled,
        )
    )
    child = ctc.child_element
    dis, sev = ctc.dis_child_element, ctc.severe_dis_child_element
    if year < 2017:
        children = [rate(child), rate(child, dis), rate(child, dis, sev)]
    else:
        children = [
            rate(child),
            rate(child) + rate(dis),
            rate(child) + rate(dis, sev),
        ]
    family = rate(ctc.family_element)
    maximum = [pence(x) for x in simulation.calculate("WTC_maximum_rate", year)]
    assert maximum == [worker] * 3
    maximum = [pence(x) for x in simulation.calculate("CTC_maximum_rate", year)]
    assert maximum == [family + x for x in children]


@pytest.mark.parametrize("year", [2018, 2019, 2024])
def test_childcare(year):
    rng = np.random.default_rng(year)
    families, expected = [], []
    for i in range(FAMILIES):
        count = 1 + i % 3
        # Whole pounds a week, a penny either side, and any amount.
        weekly = int(rng.integers(1, 200))
        charges = [weekly * 5_200 + int(rng.integers(-1, 2))]
        charges += [int(rng.integers(0, 10_000_00)) for _ in range(count - 1)]
        families.append(
            (
                [
                    {
                        "age": 35,
                        "weekly_hours": 16,
                        "working_tax_credit_reported": 1_000,
                    },
                    *({"age": 5, "childcare_expenses": x / 100} for x in charges),
                ],
                {},
            )
        )
        costs = ceil(Fraction(sum(charges), 5_200)) * 5_200
        weekly_limit = 300_00 if sum(x > 0 for x in charges) > 1 else 175_00
        limit = ceil(Fraction(weekly_limit, 7)) * days(year)
        expected.append(ceil(COVERAGE * min(costs, limit)))
    simulation = simulate(year, families)
    result = simulation.calculate("WTC_childcare_element", year)
    assert [pence(x) for x in result] == expected
