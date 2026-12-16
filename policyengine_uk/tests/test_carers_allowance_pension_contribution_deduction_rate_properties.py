"""Property-based tests for Carer's Allowance's pension contribution share.

The Carer's Allowance earnings limit tests net earnings under the Social
Security Benefit (Computation of Earnings) Regulations 1996, which deduct one
half of pension contributions from an employed earner's net earnings (reg.
10(4)(b)) and one half of pension premiums from a self-employed earner's net
profit (regs. 13(1)(b)(ii), (4)(c) and (10)(b)). Northern Ireland's 1996
Regulations (SR 1996/520) say the same. The model reads the share from
gov.dwp.carers_allowance.pension_contribution_deduction_rate.

The share tests draw working-age carers across the UK with pay and trading
profit below the tax and contribution thresholds. A separate 2026 test
includes taxable profits. A trading loss counts as nil.

1. Exactness: each pension payment gives a deduction equal to the share
   times the payment, rounded up to a whole penny (reg. 5).
2. Locality: the Housing Benefit share is reformed at the same time to a
   different value, so earnings that read Housing Benefit's share would miss
   invariant 1.
3. Eligibility follows earnings through the limit: on both sides the person
   is gainfully employed exactly when weekly earnings, with a fraction of a
   penny disregarded (reg. 5), exceed the limit. Above the limit, the
   projected taper can preserve part of the award in England and Wales.
4. Current law: the share is 0.5 in every year from 2015 (the first year the
   model simulates) to 2030.
"""

from decimal import ROUND_CEILING, Decimal

import numpy as np
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation
from policyengine_uk.system import system

CA_SHARE = "gov.dwp.carers_allowance.pension_contribution_deduction_rate"
HB_SHARE = "gov.dwp.housing_benefit.means_test.pension_contribution_deduction_rate"
# Every period the model simulates.
ALL_YEARS = "2000-01-01.2100-12-31"
COUNTRIES = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
YEARS = [2016, 2020, 2024, 2026, 2030, 2031]
# Shares on a grid of twentieths.
SHARES = [i / 20 for i in range(21) if i != 10]

PROPERTY_SETTINGS = settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)


@st.composite
def carers(draw):
    # In pence, below the tax and NI thresholds in every year drawn.
    # Together the two incomes can still cross the earnings limit.
    pay = draw(st.integers(0, 800_000))
    profit = draw(st.integers(-2_000_000, 500_000))
    earnings = pay + max(0, profit)
    employee = draw(st.integers(0, pay * 15 // 100))
    personal = draw(st.integers(0, earnings * 15 // 100))
    return dict(
        country=draw(st.sampled_from(COUNTRIES)),
        age=draw(st.integers(25, 60)),
        employment_income=pay / 100,
        # Hold wages fixed when the projected salary sacrifice cap starts.
        salary_sacrifice_broad_base_haircut=0,
        self_employment_income=profit / 100,
        employee_pension_contributions=employee / 100,
        personal_pension_contributions=personal / 100,
    ), earnings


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
    "carers_allowance_earnings",
    "is_gainfully_employed_for_carers_allowance",
    "carers_allowance_pre_overlap",
]


def calculate(people, year, reform=None):
    sim = Simulation(situation=situation(people, year), reform=reform)
    return {v: np.asarray(sim.calculate(v, year)) for v in VARIABLES}


def expected_award(country, year, ca, excess_pence):
    if country == "SCOTLAND" and year >= 2025:
        return 0  # Carer Support Payment replaces Carer's Allowance.
    if excess_pence <= 0:
        return 52 * ca.rate
    taper = ca.earnings_taper
    if country not in taper.countries:
        return 0
    weekly = max(0, ca.rate - taper.rate * excess_pence / 100)
    return 52 * taper.applies * weekly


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
    cases=st.lists(carers(), min_size=1, max_size=12),
    shares=reforms(),
    year=st.sampled_from(YEARS),
)
@example(
    cases=[
        (PENNY_OVER, 1_060_852),
        # Both a half and a quarter of 1p count as 1p, preserving £4,495.40.
        (dict(PENNY_OVER, employee_pension_contributions=0.01), 1_060_852),
        # Each payment gives its own 1p deduction at either share.
        (
            dict(
                PENNY_OVER,
                employee_pension_contributions=0.01,
                personal_pension_contributions=0.01,
            ),
            1_060_852,
        ),
    ],
    shares=dict(ca=0.25, hb=0.75),
    year=2026,
)
@example(
    # The projected 0.16% salary sacrifice adjustment leaves £12,979.20
    # of £13,000. PAYE is 20% of £409.20 and Class 1 is 8% of £409.24.
    # £12,979.20 - £81.84 - £32.74 = £12,864.62, or £19.39 over per week.
    # The projected taper pays (weekly rate - £19.39) × 52 × 182/365.
    cases=[(dict(PENNY_OVER, employment_income=13_000), 1_286_462)],
    shares=dict(ca=0.25, hb=0.75),
    year=2030,
)
def test_each_pension_payment_reduces_earnings_by_the_applicable_share(
    cases, shares, year
):
    people = [person for person, _ in cases]
    base = calculate(people, year)
    moved = calculate(
        people,
        year,
        {
            CA_SHARE: {ALL_YEARS: shares["ca"]},
            HB_SHARE: {ALL_YEARS: shares["hb"]},
        },
    )
    ca = system.parameters(f"{year}-04-30").gov.dwp.carers_allowance
    for i, (carer, before_pensions) in enumerate(cases):
        case = (carer, shares, year)
        payments = (
            round(carer["employee_pension_contributions"] * 100),
            round(carer["personal_pension_contributions"] * 100),
        )
        for values, share in ((base, 0.5), (moved, shares["ca"])):
            twentieths = round(share * 20)
            deduction = sum((p * twentieths + 19) // 20 for p in payments)
            net = before_pensions - deduction
            assert round(float(values["carers_allowance_earnings"][i]) * 100) == net, (
                case
            )
            excess = net // 52 - round(ca.earnings_limit * 100)
            gainful = bool(values["is_gainfully_employed_for_carers_allowance"][i])
            assert gainful == (excess > 0), case
            award = expected_award(carer["country"], year, ca, excess)
            actual = float(values["carers_allowance_pre_overlap"][i])
            assert round(actual * 100) == round(award * 100), case
        was = bool(base["is_gainfully_employed_for_carers_allowance"][i])
        now = bool(moved["is_gainfully_employed_for_carers_allowance"][i])
        if shares["ca"] < 0.5:
            assert now or not was, case
        else:
            assert was or not now, case


@PROPERTY_SETTINGS
@given(
    pay=st.integers(100_000, 1_200_000),
    profit=st.integers(1_257_000, 5_027_000),
    employee=st.integers(1, 50_000),
    personal=st.integers(1, 50_000),
)
@example(pay=1_060_853, profit=1_400_001, employee=1, personal=1)
def test_two_pension_payments_reduce_employee_and_trader_earnings(
    pay, profit, employee, personal
):
    """Pay is below both employment thresholds. Trading profit is in the
    2026 main Class 4 band. Each deduction rounds up separately (reg. 5)."""
    people = [
        dict(
            PENNY_OVER,
            employment_income=wages / 100,
            self_employment_income=trading / 100,
            employee_pension_contributions=employee / 100,
            personal_pension_contributions=personal / 100,
        )
        for wages, trading in ((pay, 0), (0, profit), (pay, profit))
    ]
    actual = calculate(people, 2026)["carers_allowance_earnings"]

    def up(pence):
        return int(pence.to_integral_value(rounding=ROUND_CEILING))

    pensions = up(Decimal(employee) / 2) + up(Decimal(personal) / 2)
    taxable = Decimal(profit - 1_257_000)
    trading_net = profit - up(taxable * Decimal("0.20")) - up(taxable * Decimal("0.06"))
    for result, gross in zip(actual, (pay, trading_net, pay + trading_net)):
        assert round(float(result) * 100) == gross - pensions


def test_the_share_is_one_half_in_every_year():
    for year in range(2015, 2031):
        for day in ("01-01", "04-30"):
            parameters = system.parameters(f"{year}-{day}")
            share = parameters.gov.dwp.carers_allowance
            assert share.pension_contribution_deduction_rate == 0.5, (year, day)
