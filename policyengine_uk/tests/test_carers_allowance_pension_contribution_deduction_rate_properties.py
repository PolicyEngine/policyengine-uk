"""Property-based tests for Carer's Allowance's pension contribution share.

The Carer's Allowance earnings limit tests net earnings under the Social
Security Benefit (Computation of Earnings) Regulations 1996, which deduct one
half of pension contributions from an employed earner's net earnings (reg.
10(4)(b)) and one half of pension premiums from a self-employed earner's net
profit (regs. 13(1)(b)(ii), (4)(c) and (10)(b)). Northern Ireland's 1996
Regulations (SR 1996/520) say the same. The model reads the share from
gov.dwp.carers_allowance.pension_contribution_deduction_rate.

Invariants, for any generated population of working-age carers in any UK
country and year, with pay, trading profit (a loss counts as nil) and
employee and personal pension contributions of at most 30% of earnings, so
that no floor binds:

1. Exactness: when the share moves from 0.5 to r, carers_allowance_earnings
   falls by exactly the person's contributions x (r - 0.5).
2. Locality: the Housing Benefit share is reformed at the same time to a
   different value, so earnings that read Housing Benefit's share would miss
   invariant 1.
3. Eligibility follows earnings through the limit: on both sides the person
   is gainfully employed exactly when weekly earnings, with a fraction of a
   penny disregarded (reg. 5), exceed the limit, and then has no underlying
   entitlement, except in England and Wales in 2030, when the Budget 2026 taper
   starts. A lower share can only end entitlement and a higher share can
   only restore it.
4. Current law: the share is 0.5 in every year from 2015 (the first year the
   model simulates) to 2030.
"""

from decimal import Decimal

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation
from policyengine_uk.system import system

CA_SHARE = "gov.dwp.carers_allowance.pension_contribution_deduction_rate"
HB_SHARE = "gov.dwp.housing_benefit.means_test.pension_contribution_deduction_rate"
# Every period the model simulates.
ALL_YEARS = "2000-01-01.2100-12-31"
COUNTRIES = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
YEARS = [2016, 2020, 2024, 2026, 2030]
# Shares on a grid of twentieths, each exact in binary.
SHARES = [i / 20 for i in range(21) if i != 10]
# The model stores amounts as float32, whose spacing is about 0.008 at the
# largest earnings drawn (up to 120,000), so two stored values can differ from
# the exact difference by more than a penny.
TOLERANCE = 0.05

PROPERTY_SETTINGS = settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)


@st.composite
def carers(draw):
    pay = draw(st.floats(0, 60_000, allow_nan=False))
    profit = draw(st.floats(-20_000, 60_000, allow_nan=False))
    earnings = pay + max(0.0, profit)
    # Net earnings before the pension deduction are more than 60% of
    # earnings in every year and country tested (about 70% at the top of
    # the range), so contributions of at most 30% leave them positive at
    # any share up to one.
    employee_share = draw(st.one_of(st.just(0.0), st.floats(0, 0.15)))
    personal_share = draw(st.one_of(st.just(0.0), st.floats(0, 0.15)))
    return dict(
        country=draw(st.sampled_from(COUNTRIES)),
        age=draw(st.integers(25, 60)),
        employment_income=pay,
        self_employment_income=profit,
        employee_pension_contributions=round(pay * employee_share, 2),
        personal_pension_contributions=round(earnings * personal_share, 2),
    )


@st.composite
def reforms(draw):
    ca, hb = draw(
        st.lists(st.sampled_from(SHARES), min_size=2, max_size=2, unique=True)
    )
    return dict(ca=ca, hb=hb)


def situation(people, year):
    persons, benunits, households = {}, {}, {}
    for i, carer in enumerate(people):
        name = f"carer_{i}"
        persons[name] = {
            key: {year: value} for key, value in carer.items() if key != "country"
        }
        persons[name]["care_hours"] = {year: 40}
        benunits[f"b{i}"] = {"members": [name]}
        households[f"h{i}"] = {
            "members": [name],
            "country": {year: carer["country"]},
        }
    return {"people": persons, "benunits": benunits, "households": households}


VARIABLES = [
    "pension_contributions",
    "carers_allowance_earnings",
    "is_gainfully_employed_for_carers_allowance",
    "carers_allowance_pre_overlap",
]


def calculate(people, year, reform=None):
    # Matched employees isolate net pay after the occupational deduction.
    employees = [
        dict(person, self_employment_income=0, personal_pension_contributions=0)
        for person in people
    ]
    sim = Simulation(situation=situation(people + employees, year), reform=reform)
    # Keep each variable's stored dtype, which over_limit needs.
    return {v: np.asarray(sim.calculate(v, year)) for v in VARIABLES}


def over_limit(earnings, employee, limit):
    # Reg. 5: a fraction of a penny is disregarded. ``earnings`` is the stored
    # float32, whose text is the shortest decimal that identifies it: £10,608.52
    # is stored as 10,608.51953125 but prints as 10608.52.
    # All sampled years have 365 days. A premium larger than trading
    # income uses up some pay as well.
    total = Decimal(str(earnings))
    pay = min(total, Decimal(str(employee)))
    weekly = pay / 52 + (total - pay) * 7 / 365
    return int(weekly * 100) > round(limit * 100)


# A carer one penny a week over the 2026-27 limit (10,608.52 / 52 = 204.01).
PENNY_OVER = dict(
    country="ENGLAND",
    age=45,
    employment_income=10_608.52,
    self_employment_income=0.0,
    employee_pension_contributions=0.0,
    personal_pension_contributions=0.0,
)


@PROPERTY_SETTINGS
@given(
    people=st.lists(carers(), min_size=1, max_size=24),
    shares=reforms(),
    year=st.sampled_from(YEARS),
)
@example(
    people=[dict(PENNY_OVER, employment_income=0, self_employment_income=10620)],
    shares=dict(ca=0.25, hb=0.75),
    year=2026,
)
@example(people=[PENNY_OVER], shares=dict(ca=0.25, hb=0.75), year=2026)
def test_earnings_fall_by_contributions_times_the_change_in_share(people, shares, year):
    base = calculate(people, year)
    moved = calculate(
        people,
        year,
        {
            CA_SHARE: {ALL_YEARS: shares["ca"]},
            HB_SHARE: {ALL_YEARS: shares["hb"]},
        },
    )
    limit = system.parameters(f"{year}-01-01").gov.dwp.carers_allowance.earnings_limit
    for i, carer in enumerate(people):
        case = (carer, shares, year)
        contributions = (
            carer["employee_pension_contributions"]
            + carer["personal_pension_contributions"]
        )
        stored = float(base["pension_contributions"][i])
        assert abs(stored - contributions) < TOLERANCE, case
        before = float(base["carers_allowance_earnings"][i])
        after = float(moved["carers_allowance_earnings"][i])
        if contributions > 0:
            # Floors are slack: earnings stay positive on both sides.
            assert before > 0 and after > 0, case
        # Invariants 1 and 2: exactly contributions x the change in the
        # Carer's Allowance share, not the Housing Benefit share.
        change = before - after
        assert abs(change - contributions * (shares["ca"] - 0.5)) < TOLERANCE, case
        # Invariant 3: the gainful-employment test follows earnings.
        for values in (base, moved):
            amounts = values["carers_allowance_earnings"]
            over = over_limit(amounts[i], amounts[len(people) + i], limit)
            gainful = bool(values["is_gainfully_employed_for_carers_allowance"][i])
            assert gainful == over, case
            tapers = year == 2030 and carer["country"] in ("ENGLAND", "WALES")
            if gainful and not tapers:
                assert values["carers_allowance_pre_overlap"][i] == 0, case
        was = bool(base["is_gainfully_employed_for_carers_allowance"][i])
        now = bool(moved["is_gainfully_employed_for_carers_allowance"][i])
        if shares["ca"] < 0.5:
            assert now or not was, case
        else:
            assert was or not now, case


def test_the_share_is_one_half_in_every_year():
    for year in range(2015, 2031):
        for day in ("01-01", "04-30"):
            parameters = system.parameters(f"{year}-{day}")
            share = parameters.gov.dwp.carers_allowance
            assert share.pension_contribution_deduction_rate == 0.5, (year, day)


def employed_carer(pay, employee=0, personal=0):
    return dict(
        country="ENGLAND",
        age=45,
        employment_income=pay,
        # Hold actual wages fixed through the projected salary sacrifice cap.
        salary_sacrifice_broad_base_haircut=0,
        employee_pension_contributions=employee,
        personal_pension_contributions=personal,
    )


def test_personal_pension_deduction_preserves_the_full_weekly_taper():
    year = 2031
    carer = employed_carer(12_537.27, personal=104.14)
    sim = Simulation(situation=situation([carer], year))
    # (£12,537.27 - £104.14 / 2) / 52 = £240.10 a week.
    # The 100% taper takes (£240.10 - £234) × 52 = £317.20 off the annual award.
    rate = system.parameters("2031-04-30").gov.dwp.carers_allowance.rate
    award = float(sim.calculate("carers_allowance", year)[0])
    assert rate * 52 - award == pytest.approx(317.20, abs=0.005)
    excess = sim.calculate("carers_allowance_weekly_earnings_above_limit", year)
    assert float(excess[0]) == pytest.approx(6.10, abs=0.00001)
    assert sim.calculate("is_gainfully_employed_for_carers_allowance", year)[0]


@pytest.mark.parametrize("year", [2026, 2031])
def test_weekly_earnings_after_pensions_match_decimal(year):
    # Pay is below the personal allowance and Primary Threshold. Each weekly
    # result exceeds both years' limits, so the excess reveals the pence counted.
    # The last two rows give exactly £236.01 a week and half an annual penny less.
    cases = [
        # Annual pay, employee contribution, personal contribution in pence.
        (1_253_727, 10_414, 0),
        (1_247_563, 10_105, 30_517),
        (1_247_563, 10_105, 30_518),
    ]
    people = [
        employed_carer(pay / 100, employee / 100, personal / 100)
        for pay, employee, personal in cases
    ]
    sim = Simulation(situation=situation(people, year))
    limit = system.parameters(f"{year}-04-30").gov.dwp.carers_allowance.earnings_limit
    excess = sim.calculate("carers_allowance_weekly_earnings_above_limit", year)
    for i, (pay, employee, personal) in enumerate(cases):
        # Halve the combined contributions (DMG 15386), then disregard only
        # the fraction of a penny in weekly earnings (reg. 5).
        net_pence = Decimal(pay) - Decimal(employee + personal) / 2
        weekly = (net_pence // 52) / 100
        assert limit + float(excess[i]) == pytest.approx(float(weekly), abs=0.00001)
