"""Property-based tests for the trading loss input (trading_loss).

A trading loss is entered as a positive amount, separate from the profits in
self_employment_income, and each programme reads it by its own rule.
Invariants, for any people and incomes:

1. Relief definition (ITA 2007 s.64, s.24A): trade loss relief against
   general income equals min(loss, max(£50,000, 25% of adjusted total
   income), net income), if ordinary expenses and losses beat the trading
   allowance. Otherwise the allowance applies and current loss relief is nil.
   Net income is the model's pre-pension net_income under ordinary expense
   treatment without the loss (a separate simulation); adjusted total income
   is that less the pension contributions given relief once (own contributions
   up to the greater of £3,600 and pay plus profits, none from age 75).
2. Differential: a person's Income Tax before the winter fuel payment
   charge with a loss never exceeds the same tax of the same person without
   the loss and with their income cut by the relief, taken from non-savings
   income first, then savings, then dividends. The model sets the relief and
   allowances together where they give the least tax (s. 25(2)), and the
   cut, with the allowances set against it, is one share the model weighs.
   Where the person has no savings or dividend income, every share is that
   cut, so the two taxes agree. The charge itself can differ between the
   two: it tests total income, which the relief, at Step 2, does not lower
   but the cut does.
3. Income Tax before the winter fuel payment charge never rises with the
   loss and falls by at most the relief (for people without savings income:
   the personal savings allowance steps up by £500 when someone stops being
   a higher-rate taxpayer, so with savings income a small relief can save
   more than itself). The charge moves only where the loss changes the
   person's receipt of a relevant benefit or their total income: relief
   comes at Step 2, after total income, but lower tax can end a Pension
   Credit award and with it the exemption (ITEPA 2003 s.681I(4)), and a loss
   claim replaces the trading allowance.
4. Means tests never set the loss against employed earnings or other
   income: with Income Tax before the winter fuel payment charge (what the
   means tests deduct) and NI held at the values the loss gives, every
   means-tested benefit and means-test income is what it is without the loss,
   except that UC sets it against the person's other trades' profits (UC Regs
   2013 reg 57(2) step 2), so UC, its benefit cap earnings test and the
   capped award equal the same family with those profits cut by the loss
   and every tax and NI deduction the UC formula reads held at its
   with-loss value: the totals on earnings and the parts of them in respect
   of the trade (reg 57(2) step 3), whose remainder is in respect of the
   employment (reg 55(5)(b)). Those deductions are what the person pays with
   the loss, and the parts are the model's split of that payment between the
   employment and the trade, not a loss rule. Recomputing the trade's part
   for the cut profit would move tax from the trade, where the step 3 nil
   floor can absorb it, to the employment, where nothing does. The model's
   means tests use annual tax deductions, so otherwise the loss reaches them
   through those deductions. Pension Credit's tax attribution to employed
   and self-employed earnings is held alongside them, including the actual
   Class 2/4 components replaced by notional PC deductions. The personal
   reliefs used for PC's notional tax are held too: the loss can change
   entitlement to those reliefs without offsetting PC earnings. Scotland's
   and Wales's working-age Council Tax Reduction schemes take the earnings
   of an applicant with Universal Credit from UC's own measure (SSI
   2021/249 reg 51(2); WSI 2013/3029 Sch 6 para 9), which sets the loss
   against the person's other trades' profits as UC does, so that measure
   is held with the award.
5. Tax credits (SI 2002/2006 reg 3(1) Step 4): the claimants' losses (not a
   child's) come off their applicable income, never below zero, and the award
   never falls.
6. Household income: market income falls by exactly the household's losses,
   and HBAI net income (before HBAI resets a negative figure to zero) moves
   only through the loss itself, taxes and means-tested or passported
   benefits; every other component is unchanged.
7. Class 4 (SSCBA 1992 Sch 2 para 3): Class 4 profits are self-employment
   profits after capital allowances and the trading allowance, less the
   separate Class 4 loss balance and the year's loss, never below zero.
   The Income Tax cap and relief against other income do not limit this
   deduction. Class 4 never rises with a loss; a person with no profits
   pays none whatever their loss.
8. The s.24A cap starts in 2013-14.
9. A loss-making trade, compared with the same trade making zero profit and
   no loss, never increases Income Tax before the winter fuel payment
   charge, and the charge moves only where the loss changes who in the
   household is on a relevant benefit. With paid tax and NI deductions and
   other benefit receipts held consistently, it never reduces UC, Housing
   Benefit or tax credits. This isolates each programme's loss rule: the
   model's annual tax deductions and changes to other benefits can otherwise
   lower an individual award (the tax-payment timing gap is #2108).

Comparisons allow float32 rounding: the model stores values as float32.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.variables.household.income.hbai_household_net_income import (
    HBAI_HOUSEHOLD_NET_INCOME_ADDS,
    HBAI_HOUSEHOLD_NET_INCOME_SUBTRACTS,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026
# Income tax before the winter fuel payment charge: what the means tests
# deduct. The charge depends on their awards, so they cannot deduct it.
PRE_CHARGE_TAX = "income_tax_before_winter_fuel_payment_charge"
# The benefits that exempt a person from the charge (s.681I(5)).
RELEVANT_BENEFITS = [
    "is_on_income_support",
    "is_on_income_based_jsa",
    "is_on_pension_credit",
    "is_on_income_related_esa",
    "is_on_universal_credit",
]
PROPERTY_SETTINGS = settings(
    max_examples=3,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
REGIONS = ["LONDON", "NORTH_EAST", "SCOTLAND", "WALES"]
# Means tests other than UC, compared with UC held (CTR counts UC as income).
MEANS_TESTED = [
    "housing_benefit",
    "council_tax_reduction",
    "pension_credit",
    "income_support",
    "jsa_income",
    "esa_income",
    "housing_benefit_applicable_income",
    "income_support_applicable_income",
    "council_tax_reduction_applicable_income",
    "pension_credit_income",
]
UC_TESTS = [
    "uc_earned_income",
    "universal_credit_pre_benefit_cap",
    "is_uc_benefit_cap_exempt_earnings",
    "universal_credit",
]
# HBAI components the loss may move: the loss itself, taxes, and benefits
# that are means-tested or passported from a means-tested benefit. The Warm
# Home Discount follows receipt of a qualifying means-tested benefit.
HBAI_CHANNELS = {
    "trading_loss",
    "income_tax",
    "national_insurance",
    "student_loan_repayments",
    "universal_credit",
    "housing_benefit",
    "council_tax_benefit",
    "pension_credit",
    "income_support",
    "jsa_income",
    "esa_income",
    "working_tax_credit",
    "child_tax_credit",
    "tax_free_childcare",
    "free_school_meals",
    "free_school_fruit_veg",
    "free_school_milk",
    "free_tv_licence_value",
    "healthy_start_vouchers_in_income",
    "best_start_grant",
    "best_start_foods",
    "winter_heating_payment",
    "cold_weather_payment",
    "scottish_child_payment",
    "cost_of_living_support_payment",
    "warm_home_discount",
}


def money(high):
    return st.one_of(
        st.just(0.0),
        st.floats(1, high, allow_nan=False, allow_infinity=False),
    )


def tolerance(*amounts):
    # float32 has a 24-bit significand: a few ulps of the largest amount
    # involved, plus a penny.
    return 0.01 + 4e-7 * max([abs(float(a)) for a in amounts] + [1])


@st.composite
def taxpayers(draw):
    """One working-age person with income of every taxed kind and a loss."""
    return {
        "age": draw(st.integers(18, 80)),
        "employment_income": draw(money(250_000)),
        "private_pension_income": draw(money(60_000)),
        "savings_interest_income": draw(money(40_000)),
        "dividend_income": draw(money(150_000)),
        "property_income": draw(money(40_000)),
        "self_employment_income": draw(money(80_000)),
        "personal_pension_contributions": draw(money(30_000)),
        "trading_loss": draw(money(300_000)),
        "state_pension": 0.0,
    }


def single_people(people, regions):
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, (inputs, region) in enumerate(zip(people, regions)):
        name = f"p{i}"
        situation["people"][name] = {k: {YEAR: v} for k, v in inputs.items()}
        situation["benunits"][f"b{i}"] = {"members": [name]}
        situation["households"][f"h{i}"] = {
            "members": [name],
            "region": {YEAR: region},
        }
    return situation


def calculate(situation, variables, year=YEAR):
    sim = Simulation(situation=situation)
    return {v: np.asarray(sim.calculate(v, year), dtype=float) for v in variables}


def taxpayer(**inputs):
    """A taxpayer with every taxpayers() field, zero unless given."""
    base = {
        "age": 40,
        "employment_income": 0.0,
        "private_pension_income": 0.0,
        "savings_interest_income": 0.0,
        "dividend_income": 0.0,
        "property_income": 0.0,
        "self_employment_income": 0.0,
        "personal_pension_contributions": 0.0,
        "trading_loss": 0.0,
        "state_pension": 0.0,
    }
    return {**base, **inputs}


# Cases every run checks, alongside the generated ones: relief limited by net
# income, the 25% and £50,000 caps, contributions above relevant earnings,
# no relief from age 75, profits and a loss together, and income spilling
# into savings and dividends. Repeat the cases for England and Scotland.
PINNED_TAXPAYERS = [
    taxpayer(employment_income=20_000, trading_loss=50_000),
    taxpayer(employment_income=400_000, trading_loss=300_000),
    taxpayer(employment_income=150_000, trading_loss=80_000),
    taxpayer(
        dividend_income=300_000,
        personal_pension_contributions=40_000,
        trading_loss=200_000,
    ),
    taxpayer(
        age=78,
        employment_income=300_000,
        personal_pension_contributions=40_000,
        trading_loss=100_000,
    ),
    taxpayer(self_employment_income=30_000, trading_loss=10_000),
    taxpayer(
        employment_income=5_000,
        savings_interest_income=10_000,
        dividend_income=30_000,
        trading_loss=20_000,
    ),
    taxpayer(employment_income=110_000, trading_loss=20_000),
] * 2
PINNED_REGIONS = ["LONDON"] * 8 + ["SCOTLAND"] * 8


@PROPERTY_SETTINGS
@example(PINNED_TAXPAYERS, PINNED_REGIONS)
@given(
    st.lists(taxpayers(), min_size=8, max_size=16),
    st.lists(st.sampled_from(REGIONS), min_size=16, max_size=16),
)
def test_relief_is_the_loss_within_net_income_and_the_cap(people, regions):
    without = [
        {**p, "trading_loss": 0.0, "trading_allowance_deduction": 0.0} for p in people
    ]
    a = calculate(
        single_people(people, regions),
        ["trade_loss_relief_against_general_income", "net_income"],
    )
    b = calculate(
        single_people(without, regions),
        [
            "net_income",
            "taxable_employment_income",
            "taxable_self_employment_income",
        ],
    )
    for i, person in enumerate(people):
        # Relevant UK earnings (FA 2004 s.189(2)): taxable pay and profits.
        earnings = (
            b["taxable_employment_income"][i] + b["taxable_self_employment_income"][i]
        )
        relieved = (person["age"] < 75) * min(
            person["personal_pension_contributions"], max(3_600.0, earnings)
        )
        ati = max(0.0, b["net_income"][i] - relieved)
        cap = max(50_000.0, 0.25 * ati)
        # Generated taxpayers have no receipts, capital allowances or prior
        # losses. With unknown receipts, allowance treatment fully exempts a
        # profit within £1,000; ordinary treatment wins if the loss is larger.
        profit = person["self_employment_income"]
        allowance = profit if profit <= 1_000 else 0.0
        ordinary = person["trading_loss"] > allowance
        expected = (
            min(person["trading_loss"], cap, b["net_income"][i]) if ordinary else 0.0
        )
        allowance_kept = 0.0 if ordinary else allowance
        relief = a["trade_loss_relief_against_general_income"][i]
        assert abs(relief - expected) <= tolerance(expected, ati), (person, relief)
        # Ordinary net income falls by the chosen relief or allowance.
        assert abs(
            b["net_income"][i] - allowance_kept - relief - a["net_income"][i]
        ) <= tolerance(b["net_income"][i]), person


@st.composite
def portfolio_holders(draw):
    """Pay, pension, savings and dividends only, so the reduced-income twin
    differs from the person only in those four amounts."""
    return {
        "age": draw(st.integers(18, 64)),
        "employment_income": draw(money(250_000)),
        "private_pension_income": draw(money(60_000)),
        "savings_interest_income": draw(money(40_000)),
        "dividend_income": draw(money(150_000)),
        "trading_loss": draw(money(300_000)),
        "state_pension": 0.0,
    }


def reduced(person):
    """The person's income cut by the relief in the order non-savings,
    savings, dividends, which this test computes outside the model. The model
    sets the relief and allowances where they give the least tax (ITA 2007
    s. 25(2)), so it charges no more tax than on this cut."""
    pay = person["employment_income"]
    pension = person["private_pension_income"]
    savings = person["savings_interest_income"]
    dividends = person["dividend_income"]
    total = pay + pension + savings + dividends
    relief = min(person["trading_loss"], max(50_000.0, 0.25 * total), total)
    left = relief
    out = {}
    for name, amount in [
        ("employment_income", pay),
        ("private_pension_income", pension),
        ("savings_interest_income", savings),
        ("dividend_income", dividends),
    ]:
        cut = min(left, amount)
        out[name] = amount - cut
        left -= cut
    return {**person, **out, "trading_loss": 0.0}, relief


PINNED_PORTFOLIOS = [
    {
        "age": 40,
        "employment_income": 5_000.0,
        "private_pension_income": 0.0,
        "savings_interest_income": 10_000.0,
        "dividend_income": 30_000.0,
        "trading_loss": 20_000.0,
        "state_pension": 0.0,
    },
    {
        "age": 40,
        "employment_income": 0.0,
        "private_pension_income": 0.0,
        "savings_interest_income": 0.0,
        "dividend_income": 60_000.0,
        "trading_loss": 20_000.0,
        "state_pension": 0.0,
    },
    {
        "age": 40,
        "employment_income": 300_000.0,
        "private_pension_income": 0.0,
        "savings_interest_income": 0.0,
        "dividend_income": 0.0,
        "trading_loss": 200_000.0,
        "state_pension": 0.0,
    },
    {
        "age": 40,
        "employment_income": 8_000.0,
        "private_pension_income": 12_000.0,
        "savings_interest_income": 2_000.0,
        "dividend_income": 0.0,
        "trading_loss": 15_000.0,
        "state_pension": 0.0,
    },
] * 4  # Eight cases for each of the two regions in PINNED_REGIONS.


@PROPERTY_SETTINGS
@example(PINNED_PORTFOLIOS, PINNED_REGIONS)
@given(
    st.lists(portfolio_holders(), min_size=8, max_size=16),
    st.lists(st.sampled_from(REGIONS), min_size=16, max_size=16),
)
def test_relief_never_taxes_more_than_income_cut_in_the_old_order(people, regions):
    twins = [reduced(p)[0] for p in people]
    # The winter fuel payment charge tests total income, before Step 2
    # reliefs (ITEPA 2003 s.681I(1)(b), ITA 2007 s.23), so a relief and an
    # income cut can differ in it for people of pension age.
    tax = PRE_CHARGE_TAX
    variables = [tax, "trade_loss_relief_against_general_income"]
    a = calculate(single_people(people, regions), variables)
    b = calculate(single_people(twins, regions), [tax])
    for i, person in enumerate(people):
        _, relief = reduced(person)
        assert abs(a["trade_loss_relief_against_general_income"][i] - relief) <= (
            tolerance(relief)
        ), person
        assert a[tax][i] - b[tax][i] <= 0.5 + tolerance(
            a[tax][i], person["employment_income"]
        ), (person, a[tax][i], b[tax][i])
        # With no savings or dividend income, the relief and allowances can
        # come only off non-savings income, so every share is the cut.
        if person["savings_interest_income"] == 0 and person["dividend_income"] == 0:
            assert abs(a[tax][i] - b[tax][i]) <= 0.5 + tolerance(
                a[tax][i], person["employment_income"]
            ), (person, a[tax][i], b[tax][i])


# A pensioner with a tiny Pension Credit award: Pension Credit income
# deducts tax but leaves out dividends, so with total income over £35,000 the
# award survives until the loss cuts the tax. In 2026 the relief ends it, and
# with it the exemption from the winter fuel payment charge, so Income Tax
# with the charge rises with the loss although total income does not move.
PINNED_CHARGE_TAXPAYER = taxpayer(
    age=80,
    private_pension_income=19_200,
    dividend_income=30_000,
    trading_loss=1_100,
)


@PROPERTY_SETTINGS
@example(PINNED_TAXPAYERS, PINNED_REGIONS, 0.5)
@example([PINNED_CHARGE_TAXPAYER] * 8, ["LONDON"] * 16, 0.5)
@given(
    st.lists(taxpayers(), min_size=8, max_size=16),
    st.lists(st.sampled_from(REGIONS), min_size=16, max_size=16),
    st.floats(0, 1),
)
def test_income_tax_falls_with_the_loss_by_at_most_the_relief(people, regions, share):
    smaller = [{**p, "trading_loss": p["trading_loss"] * share} for p in people]
    without = [{**p, "trading_loss": 0.0} for p in people]
    charge = "winter_fuel_payment_charge"
    total_income = "total_income_charged_to_tax"
    variables = [
        PRE_CHARGE_TAX,
        "trade_loss_relief_against_general_income",
        charge,
        total_income,
        *RELEVANT_BENEFITS,
    ]
    a = calculate(single_people(people, regions), variables)
    s = calculate(single_people(smaller, regions), variables)
    b = calculate(single_people(without, regions), variables)

    def on_relevant_benefit(result, i):
        return any(result[v][i] > 0 for v in RELEVANT_BENEFITS)

    for i, person in enumerate(people):
        tol = tolerance(b[PRE_CHARGE_TAX][i], person["employment_income"])
        assert a[PRE_CHARGE_TAX][i] <= s[PRE_CHARGE_TAX][i] + tol, person
        assert s[PRE_CHARGE_TAX][i] <= b[PRE_CHARGE_TAX][i] + tol, person
        if person["savings_interest_income"] == 0:
            saved = b[PRE_CHARGE_TAX][i] - a[PRE_CHARGE_TAX][i]
            relief = a["trade_loss_relief_against_general_income"][i]
            assert saved <= relief + tol, (person, saved, relief)
        # Each person is alone in their household, so their payment, and
        # with it the charge, follows only their own benefit receipt and
        # total income.
        for result in (a, s):
            if abs(result[charge][i] - b[charge][i]) > 0.5:
                receipt_moved = on_relevant_benefit(result, i) != (
                    on_relevant_benefit(b, i)
                )
                total_income_moved = abs(
                    result[total_income][i] - b[total_income][i]
                ) > tolerance(b[total_income][i])
                assert receipt_moved or total_income_moved, (
                    person,
                    result[charge][i],
                    b[charge][i],
                )


@st.composite
def families(draw):
    """A benefit unit with a head, maybe a partner and children, rent and
    council tax, where the adults may have a trading loss."""
    head_age = draw(st.integers(18, 80))
    adults = [head_age]
    if draw(st.booleans()):
        adults.append(draw(st.integers(18, 80)))
    # The adults are the claimant and partner, however far apart their ages;
    # the age presumption alone would read a partner 20 or more years younger
    # as the head's child. Children, without the input, are neither.
    people = [
        {
            "age": age,
            "is_claimant_or_partner": True,
            "employment_income": draw(money(60_000)),
            "self_employment_income": draw(money(30_000)),
            "private_pension_income": draw(money(20_000)),
            "savings_interest_income": draw(money(5_000)),
            "trading_loss": draw(money(40_000)),
            "hours_worked": draw(st.sampled_from([0.0, 16.0, 35.0])),
        }
        for age in adults
    ]
    for _ in range(draw(st.integers(0, 3))):
        # A child's own trading loss is never the claimants'.
        people.append(
            {"age": draw(st.integers(0, 15)), "trading_loss": draw(money(5_000))}
        )
    household = {
        "rent": draw(money(15_000)),
        "council_tax": draw(money(3_000)),
        "tenure_type": draw(st.sampled_from(["RENT_PRIVATELY", "RENT_FROM_COUNCIL"])),
        "region": draw(st.sampled_from(REGIONS)),
    }
    return people, household


def family_situation(units, overrides=None, benunit_overrides=None, year=YEAR):
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, (people, household) in enumerate(units):
        names = []
        for j, inputs in enumerate(people):
            name = f"p{i}_{j}"
            values = dict(inputs)
            if overrides is not None:
                values.update(overrides.get(name, {}))
            situation["people"][name] = {k: {year: v} for k, v in values.items()}
            names.append(name)
        situation["benunits"][f"b{i}"] = {
            "members": names,
            **{
                k: {year: v}
                for k, v in (benunit_overrides or {}).get(f"b{i}", {}).items()
            },
        }
        situation["households"][f"h{i}"] = {
            "members": names,
            **{k: {year: v} for k, v in household.items()},
        }
    return situation


def adult(**inputs):
    base = {
        "age": 40,
        "is_claimant_or_partner": True,
        "employment_income": 0.0,
        "self_employment_income": 0.0,
        "private_pension_income": 0.0,
        "savings_interest_income": 0.0,
        "trading_loss": 0.0,
        "hours_worked": 35.0,
    }
    return {**base, **inputs}


def home(rent, region="LONDON"):
    return {
        "rent": rent,
        "council_tax": 2_000.0,
        "tenure_type": "RENT_PRIVATELY",
        "region": region,
    }


PINNED_PENSION_CREDIT_PASSPORT_FAMILY = (
    [
        adult(
            age=76,
            private_pension_income=19_500.0,
            trading_loss=10_000.0,
            state_pension=0.0,
            hours_worked=0.0,
        ),
        {"age": 1, "trading_loss": 0.0},
    ],
    {
        **home(0.0),
        "household_owns_tv": True,
        "would_evade_tv_licence_fee": False,
    },
)


# Families every run checks: profits and another trade's loss under the
# benefit cap, a loss beside pay only, a child's loss, and a loss-making
# couple with pay.
PINNED_FAMILIES = [
    (
        [adult(self_employment_income=12_000.0, trading_loss=5_000.0)]
        + [{"age": a, "trading_loss": 0.0} for a in (1, 4, 7, 10)],
        home(24_000.0),
    ),
    (
        [adult(employment_income=15_000.0, trading_loss=10_000.0)],
        home(9_000.0, "NORTH_EAST"),
    ),
    (
        [adult(employment_income=20_000.0), {"age": 12, "trading_loss": 4_000.0}],
        home(8_000.0, "WALES"),
    ),
    (
        [
            adult(
                employment_income=12_000.0,
                self_employment_income=3_000.0,
                trading_loss=8_000.0,
            ),
            adult(age=38, employment_income=9_000.0, trading_loss=2_000.0),
        ],
        home(11_000.0, "SCOTLAND"),
    ),
]


# A pensioner with five children on Pension Credit and so not charged. In
# 2026 the loss cuts tax by £1,000, which ends Pension Credit and with it the
# exemption from the winter fuel payment charge (ITEPA 2003 s.681I(4)). The
# second pensioner is charged with or without the loss: total income of
# £40,000 is found before trade loss relief, and the loss leaves them off
# Pension Credit.
PINNED_PENSIONER = [
    (
        [
            adult(
                age=70,
                employment_income=3_000.0,
                private_pension_income=32_520.0,
                trading_loss=5_000.0,
                hours_worked=16.0,
            )
        ]
        + [{"age": 10, "trading_loss": 0.0} for _ in range(5)],
        home(9_000.0, "NORTH_EAST"),
    ),
    (
        [
            adult(
                age=70,
                private_pension_income=40_000.0,
                trading_loss=10_000.0,
                hours_worked=0.0,
            )
        ],
        home(9_000.0),
    ),
]


@pytest.mark.parametrize(
    ("programme", "year"),
    [("universal_credit", 2026), ("housing_benefit", 2024), ("tax_credits", 2024)],
)
@PROPERTY_SETTINGS
@example(units=PINNED_FAMILIES)
@example(units=PINNED_PENSIONER)
@given(units=st.lists(families(), min_size=4, max_size=10))
def test_zero_profit_trade_loss_cannot_raise_tax_or_reduce_programme_award(
    units, programme, year
):
    """Compare a loss-making trade with an otherwise identical zero-profit trade.

    Tax uses each person's actual liability before the winter fuel payment
    charge, and the charge moves only where the loss changes receipt of a
    relevant benefit in the household. Benefit comparisons hold paid
    deductions at the zero-loss values, including UC's earnings-only tax and
    NI. Housing Benefit is tested for continuing 2024 awards without tax
    credits: a changed credit receipt can legitimately change Housing Benefit.
    No trade has concurrent profits, so a loss cannot switch the UC benefit
    cap earnings exemption through reg. 82.
    """
    loss_making = [
        ([{**person, "self_employment_income": 0.0} for person in people], household)
        for people, household in units
    ]
    zero_profit = [
        ([{**person, "trading_loss": 0.0} for person in people], household)
        for people, household in loss_making
    ]
    benunit_inputs = {
        f"b{i}": {
            "would_claim_uc": programme == "universal_credit",
            "would_claim_housing_benefit": programme == "housing_benefit",
            "would_claim_WTC": programme == "tax_credits",
            "would_claim_CTC": programme == "tax_credits",
        }
        for i in range(len(units))
    }
    if programme == "housing_benefit":
        for inputs in benunit_inputs.values():
            inputs.update(
                tax_credits=0.0,
                working_tax_credit=0.0,
                child_tax_credit=0.0,
            )
    person_inputs = (
        {f"p{i}_0": {"housing_benefit_reported": 1_000.0} for i in range(len(units))}
        if programme == "housing_benefit"
        else {}
    )

    def simulation(population, inputs):
        return Simulation(
            situation=family_situation(population, inputs, benunit_inputs, year=year)
        )

    def values(sim, variable):
        return np.asarray(sim.calculate(variable, year), dtype=float)

    baseline = simulation(zero_profit, person_inputs)
    actual_loss = simulation(loss_making, person_inputs)
    # Before the winter fuel payment charge: a loss can end Pension Credit,
    # and with it the exemption from the charge (s.681I(4)).
    actual_tax = values(actual_loss, PRE_CHARGE_TAX)
    baseline_tax = values(baseline, PRE_CHARGE_TAX)
    assert np.all(actual_tax <= baseline_tax + 0.5), (actual_tax, baseline_tax, units)

    # The charge itself tests total income, which the loss leaves alone
    # (relief comes at Step 2), and receipt of a relevant benefit, which also
    # sets the payments. So it moves only in a household where the loss
    # changes who is on a relevant benefit.
    def on_relevant_benefit(sim):
        return np.any([values(sim, v) > 0 for v in RELEVANT_BENEFITS], axis=0)

    names = baseline.populations["person"].ids
    household = np.array([int(name.split("_")[0][1:]) for name in names])
    receipt_moved = np.bincount(
        household,
        weights=(
            on_relevant_benefit(baseline) != on_relevant_benefit(actual_loss)
        ).astype(float),
        minlength=len(units),
    )[household]
    charge = "winter_fuel_payment_charge"
    charge_moved = np.abs(values(actual_loss, charge) - values(baseline, charge)) > 0.5
    assert np.all(~charge_moved | (receipt_moved > 0)), (
        values(actual_loss, charge),
        values(baseline, charge),
        units,
    )

    deductions = [
        PRE_CHARGE_TAX,
        "national_insurance",
        "uc_income_tax_on_earnings",
        "uc_national_insurance_on_earnings",
    ]
    held = {variable: values(baseline, variable) for variable in deductions}
    mif = np.asarray(baseline.calculate("uc_mif_applies", year), dtype=bool)
    for k, name in enumerate(baseline.populations["person"].ids):
        person_inputs.setdefault(name, {}).update(
            {variable: float(held[variable][k]) for variable in deductions}
        )
        person_inputs[name]["uc_mif_applies"] = bool(mif[k])

    loss_award = values(simulation(loss_making, person_inputs), programme)
    zero_award = values(simulation(zero_profit, person_inputs), programme)
    assert np.all(loss_award >= zero_award - 0.5), (
        programme,
        loss_award,
        zero_award,
        units,
    )


@PROPERTY_SETTINGS
@example(PINNED_FAMILIES)
@example(
    [
        (
            [
                adult(age=57, trading_loss=2_399.8265339892096, hours_worked=0.0),
                adult(
                    age=18,
                    employment_income=1.0,
                    self_employment_income=24_100.0,
                    savings_interest_income=1.195,
                    trading_loss=100.0,
                    hours_worked=0.0,
                ),
                {"age": 4, "trading_loss": 1.9},
                {"age": 11, "trading_loss": 0.0},
                {"age": 13, "trading_loss": 4_999.999999999999},
            ],
            {
                "rent": 0.0,
                "council_tax": 905.6960743779131,
                "tenure_type": "RENT_FROM_COUNCIL",
                "region": "SCOTLAND",
            },
        ),
        (
            [
                adult(
                    age=62,
                    employment_income=48_163.774854368,
                    private_pension_income=18.8,
                    savings_interest_income=3_726.67143339902,
                    hours_worked=0.0,
                ),
                adult(
                    age=45,
                    employment_income=35_394.709560981835,
                    self_employment_income=24_566.859819474743,
                    savings_interest_income=2_950.8270749404533,
                    trading_loss=33_435.74658513417,
                    hours_worked=16.0,
                ),
                {"age": 11, "trading_loss": 3_414.540906596419},
                {"age": 7, "trading_loss": 0.0},
                {"age": 3, "trading_loss": 0.0},
            ],
            {
                "rent": 8_205.896001170435,
                "council_tax": 2_894.867267754779,
                "tenure_type": "RENT_PRIVATELY",
                "region": "NORTH_EAST",
            },
        ),
        (
            [
                adult(
                    age=55,
                    self_employment_income=22_244.933680665035,
                    private_pension_income=15_657.59819004124,
                    trading_loss=20_700.0,
                ),
                {"age": 8, "trading_loss": 2_806.337586256281},
            ],
            {
                "rent": 0.0,
                "council_tax": 2_169.4036386087373,
                "tenure_type": "RENT_FROM_COUNCIL",
                "region": "WALES",
            },
        ),
        (
            [
                adult(
                    age=23,
                    employment_income=1.1,
                    self_employment_income=16_997.525784723435,
                    trading_loss=27_557.714012466255,
                    hours_worked=16.0,
                )
            ],
            {
                "rent": 0.0,
                "council_tax": 1_748.2542780681022,
                "tenure_type": "RENT_PRIVATELY",
                "region": "WALES",
            },
        ),
        # CI's fifth family: the partner's loss enables a £1,260 Marriage
        # Allowance. Removing it changes PC notional tax by £252 unless
        # the statutory personal reliefs are held with the other tax inputs.
        (
            [
                adult(
                    age=57,
                    self_employment_income=26_702.388163483578,
                    private_pension_income=7_714.38595373581,
                    savings_interest_income=4_509.347498481971,
                    hours_worked=16.0,
                ),
                adult(
                    age=31,
                    private_pension_income=17_970.97909886547,
                    trading_loss=10_351.972522786527,
                ),
                {"age": 11, "trading_loss": 0.0},
            ],
            {
                "rent": 374.4475438112428,
                "council_tax": 2_056.072240654743,
                "tenure_type": "RENT_FROM_COUNCIL",
                "region": "NORTH_EAST",
            },
        ),
    ]
)
@example(
    [
        (
            [
                adult(age=18, self_employment_income=17_809.094330166412),
                {"age": 0, "trading_loss": 3_692.5341857798658},
            ],
            home(1.0, "NORTH_EAST"),
        ),
        # Actual Class 4 falls to zero with this loss, while CER deductions
        # still use the separate positive employment's 30,000 profit. Holding
        # total NI also requires holding its actual Class 4 component.
        (
            [adult(self_employment_income=30_000, trading_loss=20_000)],
            home(0.0),
        ),
    ]
)
@example(
    [
        # Removing the loss must preserve UC's Housing Benefit passport:
        # holding only final UC changed HB income from £0 to £45,976.93.
        (
            [
                adult(
                    age=63,
                    employment_income=28_997.520933585933,
                    self_employment_income=17_292.726071844652,
                    trading_loss=33_528.10659809126,
                    hours_worked=35.0,
                ),
                {"age": 7, "trading_loss": 0.0},
                {"age": 9, "trading_loss": 3_911.068241394866},
            ],
            {
                "rent": 0.0,
                "council_tax": 0.0,
                "tenure_type": "RENT_FROM_COUNCIL",
                "region": "SCOTLAND",
            },
        ),
    ]
)
@example(
    [
        # A loss larger than the profit, beside a private pension (#2832).
        # Relief of 16,000 leaves net income 53,000 and taxable income
        # 40,430: tax 37,700 x 20% + 2,730 x 40% = 8,632. Earnings are the
        # lowest slice, so the relief comes off the pension above them:
        # other income 53,000 - 49,000 = 4,000 and tax on earnings
        # (40,430 - 4,000) x 20% = 7,286. Without the trade, other income is
        # 13,000 and the tax 27,430 x 20% = 5,486, so the trade bears 1,800.
        # Class 1 is 27,430 x 8% = 2,194.40 and there is no Class 4. With
        # the loss, self-employed earnings are max(0, 9,000 - 9,000 - 1,800)
        # = 0 and employed earnings 40,000 - 5,486 - 2,194.40 = 32,319.60.
        # With the profit cut to nil and only the totals held, the trade's
        # part is recomputed as nil, all 7,286 comes off employed earnings
        # and they fall to 30,519.60. Holding the trade's part keeps 32,319.60.
        (
            [
                adult(
                    age=18,
                    employment_income=40_000.0,
                    self_employment_income=9_000.0,
                    private_pension_income=20_000.0,
                    trading_loss=16_000.0,
                    hours_worked=0.0,
                )
            ],
            {
                "rent": 0.0,
                "council_tax": 0.0,
                "tenure_type": "RENT_PRIVATELY",
                "region": "LONDON",
            },
        ),
    ]
)
@example(
    [
        # A Scottish working-age family with Universal Credit. Scotland's
        # scheme counts UC's earned income before the minimum income floor,
        # which the loss cuts to nil, so the reduction is the full council
        # tax. Holding only the award, that income came back without the loss
        # and the reduction fell to nil.
        (
            [
                adult(
                    age=62,
                    private_pension_income=10_544.828058008017,
                    trading_loss=2.00001,
                    hours_worked=16.0,
                ),
                adult(
                    age=70,
                    self_employment_income=24_241.322894102683,
                    private_pension_income=3_873.033381146696,
                    savings_interest_income=2_062.022534554826,
                    trading_loss=27_550.671978652488,
                    hours_worked=0.0,
                ),
                {"age": 5, "trading_loss": 1_055.7520263588135},
                {"age": 13, "trading_loss": 0.0},
                {"age": 5, "trading_loss": 1.1},
            ],
            {
                "rent": 0.0,
                "council_tax": 711.3180060250842,
                "tenure_type": "RENT_PRIVATELY",
                "region": "SCOTLAND",
            },
        ),
    ]
)
@given(st.lists(families(), min_size=4, max_size=10))
def test_means_tests_see_the_loss_only_through_tax(units):
    with_loss = Simulation(situation=family_situation(units))

    def values(sim, variable):
        return np.asarray(sim.calculate(variable, YEAR), dtype=float)

    names = with_loss.populations["person"].ids
    benunits = with_loss.populations["benunit"].ids
    deductions = [
        PRE_CHARGE_TAX,
        "national_insurance",
        # PC replaces these actual components with CER notional deductions;
        # hold them consistently with the total national_insurance input.
        "ni_class_2",
        "ni_class_4",
        "uc_income_tax_on_earnings",
        "uc_national_insurance_on_earnings",
        # CER 13 uses these personal reliefs for PC's notional tax. A loss
        # can alter them (for example by enabling a partner's Marriage
        # Allowance transfer), so preserve their with-loss values as well.
        "personal_allowance",
        "blind_persons_allowance",
        "marriage_allowance",
        "married_couples_allowance_deduction",
        # The legacy means tests leave out the tax on uncounted income due
        # without earnings, which reads the Step 4 split on its branch, and
        # deduct the rest (legacy_means_test_deducted_income_tax). Each is
        # recomputed from the tax components, so a loss that moves interest
        # or dividends between bands would move them with income_tax held.
        # Hold them as the tax the tests deduct.
        "legacy_means_test_income_tax",
        "legacy_means_test_uncounted_income_tax_without_earnings",
        "legacy_means_test_deducted_income_tax",
    ]
    tax = {v: values(with_loss, v) for v in deductions}
    # SPC Regs reg 17(11) substitutes CER notional deductions for the tax
    # actually attributable to profits. Holding the pre-charge tax alone also
    # holds it in the no-profit counterfactual, incorrectly setting that
    # attribution to zero. Preserve both PC tax allocations from the
    # with-loss side.
    # In the child-loss example the adult has no loss: actual/notional tax
    # is (17,809.09433 - 12,570) x 20% = 1,047.818866, and notional Class 4
    # is 5,239.09433 x 6% = 314.345660. Holding both tax allocations gives
    # PC income 17,809.09433 - 1,047.818866 - 314.345660 - 1,040 = 15,406.93
    # on both sides; the child's loss never enters the claimant's earnings.
    # Council Tax Reduction reads income tax on branches that zero earnings,
    # so holding the person's tax would also hold it on those branches. Hold
    # the scheme's deduction from the with-loss side instead.
    pc_tax = {
        v: values(with_loss, v)
        for v in [
            "pension_credit_employment_income_tax",
            "pension_credit_self_employment_income_tax",
            "council_tax_reduction_tax_deduction",
        ]
    }
    loss = values(with_loss, "trading_loss")
    profits = values(with_loss, "self_employment_income")
    mif = np.asarray(with_loss.calculate("uc_mif_applies", YEAR))
    uc = values(with_loss, "universal_credit")
    uc_pre_cap = values(with_loss, "universal_credit_pre_benefit_cap")
    hb = values(with_loss, "housing_benefit")
    # The parts of UC's tax and NI deductions in respect of the trade (reg
    # 57(2) step 3). The UC formula takes them off the trade total and the
    # rest of the totals off employed earnings (reg 55(5)(b)), so the netted
    # world holds them with the totals: they split what the person pays with
    # the loss, and recomputing them for the cut profit would move tax
    # between the employment and the trade.
    uc_trade_deductions = {
        v: values(with_loss, v)
        for v in ["uc_income_tax_on_trade", "uc_national_insurance_on_trade"]
    }
    # The devolved working-age CTR schemes count, with UC, UC's own earned
    # income measure (Scotland's before the minimum income floor), which
    # nets the loss as UC does. Hold it with the award in the no-loss
    # world; the netted world recomputes it for the UC tests.
    uc_assessed_earnings = {
        v: values(with_loss, v)
        for v in [
            "uc_individual_earned_income",
            "uc_individual_earned_income_before_mif",
        ]
    }

    def held(k, **extra):
        return {
            "trading_loss": 0.0,
            **{v: float(tax[v][k]) for v in deductions},
            **extra,
        }

    # Every means test but UC: the loss reaches them only through the tax.
    # Housing Benefit's UC passport reads entitlement before the benefit
    # cap, so preserve that amount alongside the final award.
    no_loss = Simulation(
        situation=family_situation(
            units,
            {
                name: held(
                    k,
                    **{
                        v: float(uc_assessed_earnings[v][k])
                        for v in uc_assessed_earnings
                    },
                )
                for k, name in enumerate(names)
            },
            {
                b: {
                    "universal_credit": float(uc[k]),
                    "universal_credit_pre_benefit_cap": float(uc_pre_cap[k]),
                    **{v: float(pc_tax[v][k]) for v in pc_tax},
                }
                for k, b in enumerate(benunits)
            },
        )
    )
    for variable in MEANS_TESTED:
        a, b = values(with_loss, variable), values(no_loss, variable)
        assert np.allclose(a, b, atol=0.5), (variable, a, b, units)
    # UC: as if the loss had cut the person's other trades' profits.
    netted = Simulation(
        situation=family_situation(
            units,
            {
                name: held(
                    k,
                    self_employment_income=float(profits[k] - min(loss[k], profits[k])),
                    uc_mif_applies=bool(mif[k]),
                    **{
                        v: float(uc_trade_deductions[v][k]) for v in uc_trade_deductions
                    },
                )
                for k, name in enumerate(names)
            },
            # The cap counts Housing Benefit, which reads profits before any
            # loss: hold it at the with-loss value.
            {b: {"housing_benefit": float(hb[k])} for k, b in enumerate(benunits)},
        )
    )
    for variable in UC_TESTS:
        a, b = values(with_loss, variable), values(netted, variable)
        assert np.allclose(a, b, atol=0.5), (variable, a, b, units)


@PROPERTY_SETTINGS
@example(PINNED_FAMILIES)
@given(st.lists(families(), min_size=4, max_size=10))
def test_tax_credit_income_falls_by_the_claimants_losses(units):
    year = 2024
    without = [
        ([{**p, "trading_loss": 0.0} if "trading_loss" in p else p for p in people], h)
        for people, h in units
    ]

    def run(us):
        situation = family_situation(us)
        for person in situation["people"].values():
            for key, value in list(person.items()):
                person[key] = {year: value[YEAR]}
        for household in situation["households"].values():
            for key, value in list(household.items()):
                if key != "members":
                    household[key] = {year: value[YEAR]}
        sim = Simulation(situation=situation)
        return {
            v: np.asarray(sim.calculate(v, year), dtype=float)
            for v in ["tax_credits_applicable_income", "tax_credits"]
        }, sim

    a, sim = run(units)
    b, _ = run(without)
    members = sim.calculate("is_claimant_or_partner", year)
    loss = np.asarray(sim.calculate("trading_loss", year), dtype=float)
    benunit_loss = sim.map_result(loss * members, "person", "benunit")
    expected = np.maximum(0, b["tax_credits_applicable_income"] - benunit_loss)
    # On income-related IS, ESA or JSA the applicable income is nil anyway.
    on_exempt = b["tax_credits_applicable_income"] == 0
    assert np.allclose(
        a["tax_credits_applicable_income"], np.where(on_exempt, 0, expected), atol=0.5
    ), (a, expected, units)
    assert np.all(a["tax_credits"] >= b["tax_credits"] - 0.5), units


@PROPERTY_SETTINGS
@example(PINNED_FAMILIES)
@example([PINNED_PENSION_CREDIT_PASSPORT_FAMILY])
@given(st.lists(families(), min_size=4, max_size=10))
def test_household_income_moves_only_through_its_channels(units):
    without = [
        ([{**p, "trading_loss": 0.0} if "trading_loss" in p else p for p in people], h)
        for people, h in units
    ]
    components = sorted(
        set(HBAI_HOUSEHOLD_NET_INCOME_ADDS + HBAI_HOUSEHOLD_NET_INCOME_SUBTRACTS)
    )
    # HBAI income before the reset to zero: the channel identity holds for the
    # sum of components, which the reset breaks once income crosses zero.
    hbai = "hbai_household_net_income_before_reset_to_zero"
    variables = components + ["household_market_income", hbai]
    a_sim = Simulation(situation=family_situation(units))
    b_sim = Simulation(situation=family_situation(without))

    def household_values(sim, variable):
        values = np.asarray(sim.calculate(variable, YEAR), dtype=float)
        entity = sim.tax_benefit_system.get_variable(variable).entity.key
        if entity == "household":
            return values
        return sim.map_result(values, entity, "household")

    a = {v: household_values(a_sim, v) for v in variables}
    b = {v: household_values(b_sim, v) for v in variables}
    losses = a["trading_loss"]
    assert np.allclose(
        a["household_market_income"], b["household_market_income"] - losses, atol=0.5
    )
    for variable in components:
        if variable not in HBAI_CHANNELS:
            assert np.allclose(a[variable], b[variable], atol=0.5), variable
    channels = sum(
        (a[v] - b[v]) * (1 if v in HBAI_HOUSEHOLD_NET_INCOME_ADDS else -1)
        for v in components
        if v in HBAI_CHANNELS
    )
    assert np.allclose(
        a[hbai] - b[hbai],
        channels,
        atol=1,
    )


def test_loss_can_remove_pension_credit_and_its_tv_licence_passport():
    """The annual tax deduction can change Pension Credit and its passport."""
    people, household = PINNED_PENSION_CREDIT_PASSPORT_FAMILY
    without = ([{**p, "trading_loss": 0.0} for p in people], household)
    variables = ["income_tax", "pension_credit", "free_tv_licence_value"]
    loss = calculate(
        family_situation([PINNED_PENSION_CREDIT_PASSPORT_FAMILY]), variables
    )
    zero = calculate(family_situation([without]), variables)
    assert zero["income_tax"][0] == pytest.approx(1_386.0, abs=0.01)
    assert loss["income_tax"][0] == 0
    assert zero["pension_credit"][0] > 0
    assert loss["pension_credit"][0] == 0
    assert zero["free_tv_licence_value"][0] > 0
    assert loss["free_tv_licence_value"][0] == 0


@PROPERTY_SETTINGS
@example(PINNED_TAXPAYERS, PINNED_REGIONS, [5_000.0] * 16)
@given(
    st.lists(taxpayers(), min_size=8, max_size=16),
    st.lists(st.sampled_from(REGIONS), min_size=16, max_size=16),
    st.lists(money(20_000), min_size=16, max_size=16),
)
def test_class_4_profits_net_of_the_loss_balance(people, regions, brought_forward):
    people = [
        {
            **p,
            "loss_relief": b,
            "ni_class_4_losses_brought_forward": b,
            "capital_allowances": 0.0,
            "trading_allowance_deduction": 0.0,
        }
        for p, b in zip(people, brought_forward)
    ]
    without = [{**p, "trading_loss": 0.0} for p in people]
    variables = [
        "ni_class_4_profits",
        "ni_class_4",
    ]
    a = calculate(single_people(people, regions), variables)
    b = calculate(single_people(without, regions), variables)
    for i, person in enumerate(people):
        expected = max(
            0.0,
            person["self_employment_income"]
            - person["capital_allowances"]
            - person["trading_allowance_deduction"]
            - person["trading_loss"]
            - person["ni_class_4_losses_brought_forward"],
        )
        assert abs(a["ni_class_4_profits"][i] - expected) <= tolerance(
            person["self_employment_income"]
        ), person
        assert a["ni_class_4"][i] <= b["ni_class_4"][i] + tolerance(
            b["ni_class_4"][i]
        ), person
        if person["self_employment_income"] == 0:
            assert a["ni_class_4"][i] == 0, person


def test_cap_starts_in_2013_14():
    cap = CountryTaxBenefitSystem().parameters.gov.hmrc.income_tax.reliefs.cap
    assert cap.amount("2013-04-05") == np.inf
    assert cap.amount("2013-04-06") == 50_000
    assert cap.rate("2013-04-06") == 0.25
