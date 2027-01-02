"""Property-based tests for how the means tests value capital.

Universal Credit and each legacy means test calculate capital in the United
Kingdom at its current market or surrender value less 10% where there would
be expenses attributable to sale, and less any encumbrance secured on it (UC
Regs 2013 reg. 49(1); HB Regs 2006 reg. 47; HB (SPC) Regs 2006 reg. 45; IS
Regs 1987 reg. 49; JSA Regs 1996 reg. 111; ESA Regs 2008 reg. 113; SPC Regs
2002 reg. 19). A bank or building society account is valued at its balance
(ADM H1675); land and property always have costs of sale (H1606) and shares
are valued less 10% (H1665). The households here hold share-like wealth only
as unitemised corporate_wealth, which all takes the 10%; itemised holdings
(unit trusts and ISAs without it) are tested in test_capital_share_components.

Invariants, for any generated population of single-adult households:

1. Non-increasing: every programme's assessable capital is at most the same
   household's capital with the deduction switched off (rate 0, no debt).
2. Cash only: a household holding only savings and a cash ISA has the same
   capital with the deduction on or off, equal to the two balances.
3. Differential: capital equals a direct implementation of the regulation,
   savings + sum over sources of max(0, 90% of value - secured debt), where
   the test itself fixes which assets take the 10% (land, property and
   shares, not cash), so a wrong parameter list fails it.
4. Monotone: a higher sale-expense rate, or more secured debt, never raises
   capital.
5. Isolation: debt secured on one source never takes capital below the value
   of the household's unencumbered sources, and capital is never negative.
   (Isolation between two encumbered sources is pinned by the differential and
   by a YAML case.)
6. Pennies: 90% of any whole-penny value stored as a float32 input is the
   exact figure rounded down (the legacy benefits) or to the nearest penny
   (Universal Credit and Housing Benefit), checked in integer pence up to
   131,071.99, the largest value float32 holds to the penny.
7. Never rounds the wrong way: for any stored value, whole penny or not, the
   result is within a penny below 90% of the exact stored value when rounding
   down, and within half a penny of it when rounding to the nearest penny.
   The same holds for a float32 value widened to float64, as a benefit unit's
   maximum over its household's values is.
8. Whole pennies through the model: every programme counts whole-penny
   savings, shares and Lifetime ISA balances to the penny: savings in full,
   shares at 90% and a Lifetime ISA at 75% below its charge-free age, each
   rounded by the programme's rule, and a Lifetime ISA in full from that age.
"""

from fractions import Fraction
from functools import reduce

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import Person, Variable
from policyengine_uk.model_api import YEAR as YEAR_PERIOD
from policyengine_uk.utils.capital_valuation import (
    exact_amount,
    exact_total,
    less_sale_expenses,
)
from policyengine_uk.variables.input.owned_land_secured_debt import (
    owned_land_secured_debt,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026
PROPERTY_SETTINGS = settings(
    max_examples=5,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
# Assessable capital variable -> parameter node holding its sources and
# sale-expense rule. Pension Credit counts only pension-age adults; Housing
# Benefit is checked at both ages, disregarding all capital for pension-age
# Guarantee Credit recipients (HB (SPC) Regs 2006 reg. 26); the others are
# checked on working-age adults.
PROGRAMMES = {
    "uc_assessable_capital": "gov.dwp.universal_credit.means_test.capital",
    "housing_benefit_assessable_capital": "gov.dwp.housing_benefit.means_test.capital",
    "income_support_assessable_capital": "gov.dwp.income_support.means_test.capital",
    "jsa_income_assessable_capital": "gov.dwp.JSA.income.capital",
    "esa_income_assessable_capital": "gov.dwp.ESA.income.capital",
    "pension_credit_assessable_capital": "gov.dwp.pension_credit.income.capital",
}
PENSION_AGE_ONLY = {"pension_credit_assessable_capital"}
# The assets whose sale incurs expenses, fixed here from the law rather than
# read from the parameters: real property always (ADM H1606), shares (H1665),
# and unitemised corporate wealth with them; never a bank or building society
# balance (H1675).
SALE_EXPENSE_ASSETS = {
    "owned_land",
    "other_residential_property_value",
    "non_residential_property_value",
    "overseas_property_value",
    "other_property_value",
    "share_like_capital_with_sale_expenses",
}
LEGAL_RATE = 0.1
ASSETS = [
    "savings",
    "cash_isa",
    "owned_land",
    "corporate_wealth",
    "other_residential_property_value",
    "non_residential_property_value",
    "overseas_property_value",
    "other_property_value",
]
# Ordinary savings and a cash ISA are both deposit balances, counted in full.
CASH_ASSETS = ("savings", "cash_isa")
# The capital sources count shares in share_like_capital's two parts. These
# households hold share-like wealth only as unitemised corporate_wealth, so
# all of it is in the part with expenses of sale and none is without.
INPUT_OF = {"share_like_capital_with_sale_expenses": "corporate_wealth"}
NIL_SOURCES = {"share_like_capital_without_sale_expenses"}


def asset(unit, source):
    if source in NIL_SOURCES:
        return 0.0
    return unit["assets"][INPUT_OF.get(source, source)]


DEBTS = {
    "owned_land": "owned_land_secured_debt",
    "other_residential_property_value": "other_residential_property_secured_debt",
    "non_residential_property_value": "non_residential_property_secured_debt",
}
amount = st.one_of(st.just(0.0), st.floats(0, 400_000, allow_nan=False))


@st.composite
def households(draw, cash_only=False):
    assets = {asset: draw(amount) for asset in ASSETS}
    debts = {debt: draw(amount) for debt in DEBTS.values()}
    if cash_only:
        assets = {asset: 0.0 for asset in ASSETS} | {
            cash: assets[cash] for cash in CASH_ASSETS
        }
        debts = {debt: 0.0 for debt in debts}
    # About half the units do not claim Universal Credit, so the Housing
    # Benefit passport cannot remove every working-age unit from the
    # differential below.
    return dict(
        age=draw(st.sampled_from([30, 70])),
        claims_uc=draw(st.booleans()),
        assets=assets,
        debts=debts,
    )


def situation(units, debt_scale=1.0):
    people, benunits, homes = {}, {}, {}
    for i, unit in enumerate(units):
        people[f"p{i}"] = {"age": {YEAR: unit["age"]}}
        benunits[f"b{i}"] = {
            "members": [f"p{i}"],
            "would_claim_uc": {YEAR: unit["claims_uc"]},
        }
        homes[f"h{i}"] = {
            "members": [f"p{i}"],
            **{k: {YEAR: v} for k, v in unit["assets"].items()},
            **{k: {YEAR: v * debt_scale} for k, v in unit["debts"].items()},
        }
    return {"people": people, "benunits": benunits, "households": homes}


def rate_reform(rate):
    return {
        f"{node}.sale_expenses.rate": {str(YEAR): rate} for node in PROGRAMMES.values()
    }


def calculate(units, rate=None, debt_scale=1.0):
    sim = Simulation(
        situation=situation(units, debt_scale),
        reform=None if rate is None else rate_reform(rate),
    )
    values = {v: np.asarray(sim.calculate(v, YEAR), dtype=float) for v in PROGRAMMES}
    values["guarantee_credit"] = np.asarray(sim.calculate("guarantee_credit", YEAR))
    values["hb_passported"] = np.asarray(
        sim.calculate("housing_benefit_on_passporting_benefit", YEAR)
    )
    return sim, values


def parameter_node(sim, path):
    return reduce(getattr, path.split("."), sim.tax_benefit_system.parameters(YEAR))


@pytest.mark.parametrize("variable", PROGRAMMES)
def test_empty_household_sources_leave_only_personal_capital_or_reports(variable):
    age = 75 if variable in PENSION_AGE_ONLY else 40
    units = {
        "first": {"members": ["p"], "would_claim_uc": {YEAR: False}},
        "second": {
            "members": ["q"],
            "would_claim_uc": {YEAR: False},
            "pension_credit_reported_capital": {YEAR: 2_000},
            "uc_reported_capital": {YEAR: 3_000},
        },
    }
    sim = Simulation(
        situation={
            "people": {
                name: {
                    "age": {YEAR: age},
                    "lifetime_isa_countable_capital": {YEAR: 500},
                }
                for name in ("p", "q")
            },
            "benunits": units,
            "households": {"home": {"members": ["p", "q"], "savings": {YEAR: 10_000}}},
        },
        reform={f"{PROGRAMMES[variable]}.sources": {str(YEAR): []}},
    )
    reported = {
        "pension_credit_assessable_capital": 2_000,
        "uc_assessable_capital": 3_000,
    }
    assert list(sim.calculate(variable, YEAR)) == [500, reported.get(variable, 500)]


@pytest.mark.parametrize(
    "debt,expected", [(2_000.73, 15_999.99), (2_000.72, 16_000), (2_000.71, 16_000.01)]
)
def test_scottish_ctr_land_debt_at_the_capital_limit(debt, expected):
    sim = Simulation(
        situation={
            "people": {"applicant": {"age": {YEAR: 40}}},
            "benunits": {
                "unit": {
                    "members": ["applicant"],
                    "would_claim_uc": {YEAR: True},
                    "would_claim_council_tax_reduction": {YEAR: True},
                }
            },
            "households": {
                "home": {
                    "members": ["applicant"],
                    "country": {YEAR: "SCOTLAND"},
                    "local_authority": {YEAR: "GLASGOW_CITY"},
                    "council_tax_reduction_maximum_eligible_liability": {YEAR: 2_000},
                    "owned_land": {YEAR: 20_000.80},
                    "owned_land_secured_debt": {YEAR: debt},
                }
            },
        }
    )
    capital = sim.calculate("council_tax_reduction_assessable_capital", YEAR)[0]
    award = sim.calculate("simulated_council_tax_reduction_benunit", YEAR)[0]
    assert (capital, award > 0) == (np.float32(expected), expected <= 16_000)


def test_land_debt_cites_the_schemes_that_value_standalone_land():
    documentation = owned_land_secured_debt.documentation
    assert "Council Tax Reduction" in documentation
    assert "Universal Credit regulation 49" in documentation
    for provision in (
        "uksi/2002/1792/regulation/19",
        "uksi/2006/213/regulation/47",
        "uksi/2006/214/regulation/45",
        "uksi/1987/1967/regulation/49",
        "uksi/1996/207/regulation/111",
        "uksi/2008/794/regulation/113",
        "uksi/2012/2885/schedule/1/paragraph/32",
        "ssi/2021/249/regulation/70",
    ):
        assert (
            f"https://www.legislation.gov.uk/{provision}"
            in owned_land_secured_debt.reference
        )


def applies(variable, unit, guarantee_credit=0.0, hb_passported=False):
    if variable == "housing_benefit_assessable_capital":
        # A family on a passporting benefit has nil HB capital
        # (housing_benefit_on_passporting_benefit, on main since #1927).
        if hb_passported:
            return False
        return unit["age"] < 67 or guarantee_credit <= 0
    return (unit["age"] >= 67) == (variable in PENSION_AGE_ONLY)


def expected_capital(unit, node, variable=None):
    """Reg. 49(1) applied source by source, independently of the model."""
    total = 0.0
    if variable == "uc_assessable_capital":
        # Universal Credit values countable property on its own path
        # (property_sources), outside the financial sources.
        for source in [
            "owned_land",
            "other_residential_property_value",
            "non_residential_property_value",
            "overseas_property_value",
            "other_property_value",
        ]:
            total += max(
                0.0,
                asset(unit, source) * (1 - LEGAL_RATE)
                - unit["debts"].get(DEBTS.get(source), 0.0),
            )
    for source in node.sources:
        value = asset(unit, source)
        if source in SALE_EXPENSE_ASSETS:
            value *= 1 - LEGAL_RATE
        if source in DEBTS:
            value = max(0.0, value - unit["debts"][DEBTS[source]])
        total += value
    return total


def close(a, b):
    return abs(a - b) <= 1 + 1e-6 * abs(b)


def check_valuation(units):
    """Assert the valuation invariants; count which Housing Benefit branches ran."""
    sim, valued = calculate(units)
    _, full = calculate(units, rate=0.0, debt_scale=0.0)
    hb_checked = {"passported_nil": 0, "working_age_differential": 0}
    for variable, path in PROGRAMMES.items():
        node = parameter_node(sim, path)
        assert node.sale_expenses.rate == LEGAL_RATE
        assert "savings" in node.sources
        counted = set(node.sources)
        # Every name on the sale-expense list must be a counted source:
        # valued_capital values only the names in node.sources, so it never
        # values a listed name outside them, and the intersection check below
        # can't see one.
        assert set(node.sale_expenses.sources) <= counted, (
            variable,
            sorted(set(node.sale_expenses.sources) - counted),
        )
        assert set(node.sale_expenses.sources) & counted == (
            SALE_EXPENSE_ASSETS & counted
        ), variable
        hb = variable == "housing_benefit_assessable_capital"
        for i, unit in enumerate(units):
            gc = valued["guarantee_credit"][i]
            assert valued[variable][i] >= 0, (variable, unit)
            assert valued[variable][i] <= full[variable][i] + 0.01, (variable, unit)
            if hb and valued["hb_passported"][i]:
                assert valued[variable][i] == 0, unit
                hb_checked["passported_nil"] += 1
            if hb and unit["age"] >= 67 and gc > 0:
                assert valued[variable][i] == 0, unit
            if applies(variable, unit, gc, valued["hb_passported"][i]):
                expected = expected_capital(unit, node, variable)
                assert close(valued[variable][i], expected), (variable, unit)
                if hb and unit["age"] < 67 and expected > 0:
                    hb_checked["working_age_differential"] += 1
                # Debt secured on property never reaches the other assets.
                floor = sum(
                    asset(unit, s) * (1 - LEGAL_RATE * (s in SALE_EXPENSE_ASSETS))
                    for s in node.sources
                    if s not in DEBTS
                )
                assert valued[variable][i] >= floor - 1, (variable, unit)
    return hb_checked


@PROPERTY_SETTINGS
@given(st.lists(households(), min_size=20, max_size=200))
def test_valuation_matches_the_regulation_and_never_adds_capital(units):
    check_valuation(units)


def test_housing_benefit_branches_are_both_exercised():
    """Fixed units that a passport cannot hide: one claims UC with £5,000 of
    savings (UC passports it to nil HB capital), one declines UC and holds a
    mortgaged second home (its HB capital is checked against reg 47)."""
    no_debt = {debt: 0.0 for debt in DEBTS.values()}
    units = [
        dict(
            age=30,
            claims_uc=True,
            assets={asset: 0.0 for asset in ASSETS} | {"savings": 5_000.0},
            debts=no_debt,
        ),
        dict(
            age=30,
            claims_uc=False,
            assets={asset: 0.0 for asset in ASSETS}
            | {"savings": 2_000.0, "other_residential_property_value": 100_000.0},
            debts=no_debt | {"other_residential_property_secured_debt": 60_000.0},
        ),
    ]
    hb_checked = check_valuation(units)
    assert hb_checked["passported_nil"] >= 1
    assert hb_checked["working_age_differential"] >= 1


@PROPERTY_SETTINGS
@given(st.lists(households(cash_only=True), min_size=20, max_size=200))
def test_cash_only_households_have_no_deduction(units):
    _, valued = calculate(units)
    _, full = calculate(units, rate=0.0)
    for variable in PROGRAMMES:
        assert np.allclose(valued[variable], full[variable]), variable
        for i, unit in enumerate(units):
            if applies(
                variable,
                unit,
                valued["guarantee_credit"][i],
                valued["hb_passported"][i],
            ):
                cash = sum(unit["assets"][asset] for asset in CASH_ASSETS)
                assert close(valued[variable][i], cash), variable


@PROPERTY_SETTINGS
@given(
    st.lists(households(), min_size=20, max_size=200),
    st.floats(0, 0.5),
    st.floats(0, 0.5),
    st.floats(0, 2),
)
def test_capital_is_non_increasing_in_rate_and_secured_debt(units, r1, r2, scale):
    low, high = sorted([r1, r2])
    _, at_low = calculate(units, rate=low)
    _, at_high = calculate(units, rate=high)
    _, more_debt = calculate(units, rate=low, debt_scale=1 + scale)
    for variable in PROGRAMMES:
        assert np.all(at_high[variable] <= at_low[variable] + 0.01), variable
        assert np.all(more_debt[variable] <= at_low[variable] + 0.01), variable


@settings(max_examples=200, deadline=None, derandomize=True)
@given(st.lists(st.integers(0, 13_107_199), min_size=1, max_size=1_000))
# 16,001 is 14,400.8994 after a float32 multiplication; 1,000.10 is stored as
# 1,000.0999756; 90% of 2.30 is 206.99999999999997 pence in float64; 90% of
# 16,666.65 is 14,999.985, a half penny.
@example([1_600_100, 100_010, 230, 1_666_665])
def test_sale_expenses_round_to_the_penny(pence):
    stored = np.asarray(pence, dtype=np.int64).astype(np.float32) / np.float32(100)
    # A benefit unit's maximum over its household's float32 values is float64.
    for value in (stored, stored.astype(np.float64)):
        assert np.round(exact_amount(value) * 100).astype(np.int64).tolist() == pence
        down = less_sale_expenses(value, LEGAL_RATE, True)
        nearest = less_sale_expenses(value, LEGAL_RATE, False)
        assert down.dtype == nearest.dtype == np.float64
        assert np.round(down * 100).astype(np.int64).tolist() == [
            9 * amount // 10 for amount in pence
        ]
        assert np.round(nearest * 100).astype(np.int64).tolist() == [
            (9 * amount + 5) // 10 for amount in pence
        ]


@settings(max_examples=300, deadline=None, derandomize=True)
@given(
    st.sampled_from([1_000_000, 1_600_000]),
    st.lists(st.integers(0, 400_000), min_size=1, max_size=4),
)
@example(1_000_000, [500_001, 400_012])
@example(1_600_000, [500_002])
def test_a_total_of_exactly_the_limit_does_not_exceed_it(limit, pence):
    def total(amounts):
        return exact_total(sum(exact_amount(np.float32(n / 100)) for n in amounts))

    assert total([*pence, limit - sum(pence)]) == limit / 100
    assert total([*pence, limit - sum(pence) + 1]) > limit / 100


def test_share_valuation_matches_the_adm_worked_example():
    # ADM H1665 and DMG 84763: 250 shares at 4.1375 are 1,034.375, and less
    # 10% for the expenses of sale that is 930.9375: 930.93 rounded down, as
    # the legacy benefits do, or 930.94 to the nearest penny, as Universal
    # Credit does (UC Regs 2013 reg. 6(1)).
    for stored in (1034.375, np.float32(1034.375)):
        assert less_sale_expenses(stored, LEGAL_RATE, True) == 930.93
        assert less_sale_expenses(stored, LEGAL_RATE, False) == 930.94


@settings(max_examples=200, deadline=None, derandomize=True)
@given(
    st.lists(
        st.floats(0, 1_000_000, allow_nan=False, width=32), min_size=1, max_size=500
    )
)
@example([1034.375, 10352.055, 0.005, 999_999.875, 140_000.015625])
def test_sale_expenses_never_round_the_wrong_way(values):
    stored = np.asarray(values, dtype=np.float32)
    exact = exact_amount(stored)
    assert np.array_equal(exact, exact_amount(stored.astype(np.float64)))
    # From 131,072 float32 cannot hold every penny, so no penny is identified
    # and the value is kept as stored. The result is then within a penny of
    # the stored value's figure, not of every penny it could have been stored
    # from: 140,000.01 and 140,000.02 are both stored as 140,000.015625, and
    # 90% of that rounds down to 126,000.01, a penny above 140,000.01's.
    large = stored >= 131_072
    assert np.array_equal(exact[large], stored[large].astype(np.float64))
    # Storage error is removed only within half a unit of the stored value's
    # own precision, so a value is never moved to a penny it was not stored
    # from.
    assert np.all(
        np.abs(exact - stored.astype(np.float64))
        <= np.spacing(np.abs(stored)).astype(np.float64) / 2
    )
    down = less_sale_expenses(stored, LEGAL_RATE, True)
    nearest = less_sale_expenses(stored, LEGAL_RATE, False)
    for value, low, near in zip(exact.tolist(), down.tolist(), nearest.tolist()):
        # Exact rational arithmetic on the value the helper works from, with
        # the helper's millionth-of-a-penny allowance for binary noise.
        target = Fraction(value) * Fraction(9, 10)
        noise = Fraction(1, 100_000_000)
        assert target - Fraction(1, 100) - noise < Fraction(low) <= target + noise
        assert abs(Fraction(near) - target) <= Fraction(1, 200) + noise


ROUNDS_DOWN = {
    "uc_assessable_capital": False,
    "housing_benefit_assessable_capital": False,
    "income_support_assessable_capital": True,
    "jsa_income_assessable_capital": True,
    "esa_income_assessable_capital": True,
    "pension_credit_assessable_capital": True,
}


def whole_penny_situation(rows):
    people, benunits, homes = {}, {}, {}
    for i, (savings, shares, lisa, age) in enumerate(rows):
        people[f"p{i}"] = {
            "age": {YEAR: age},
            "lifetime_isa_balance": {YEAR: lisa / 100},
        }
        benunits[f"b{i}"] = {"members": [f"p{i}"]}
        homes[f"h{i}"] = {
            "members": [f"p{i}"],
            "savings": {YEAR: savings / 100},
            "corporate_wealth": {YEAR: shares / 100},
        }
    return {"people": people, "benunits": benunits, "households": homes}


@PROPERTY_SETTINGS
@given(
    st.lists(
        st.tuples(
            st.integers(0, 6_000_000),
            st.integers(0, 6_000_000),
            st.integers(0, 1_500_000),
            st.sampled_from([30, 70]),
        ),
        min_size=20,
        max_size=100,
    )
)
# 16,000.01 of savings is over every 16,000 limit; 1,000.10 and 12,345.67
# lose a penny if float32 storage error reaches a floor; a Lifetime ISA of
# 0.24 or 1,000.04 counts 0.18 or 750.03 under 60. 75% of a 0.26 balance is
# 0.195 and of 1,000.30 is 750.225, half pennies, which float32 stores just
# below: with 15,999.81 or 15,249.77 of savings the capital is 16,000.01 or
# 16,000.00 to the nearest penny, and 16,000.00 or 15,999.99 rounded down.
@example(
    [
        (1_600_001, 0, 0, 30),
        (100_010, 0, 0, 30),
        (1_234_567, 0, 0, 70),
        (159_992, 1_600_010, 0, 30),
        (0, 0, 24, 30),
        (0, 0, 100_004, 30),
        (1_599_981, 0, 26, 30),
        (1_524_977, 0, 100_030, 30),
    ]
    * 3
)
def test_whole_pennies_are_counted_to_the_penny(rows):
    sim = Simulation(situation=whole_penny_situation(rows))
    values = {v: np.asarray(sim.calculate(v, YEAR), dtype=float) for v in PROGRAMMES}
    gc = np.asarray(sim.calculate("guarantee_credit", YEAR))
    passported = np.asarray(
        sim.calculate("housing_benefit_on_passporting_benefit", YEAR)
    )
    savings_credit_only = np.asarray(
        sim.calculate("in_receipt_of_savings_credit_only", YEAR)
    )
    for variable, round_down in ROUNDS_DOWN.items():
        for i, (savings, shares, lisa, age) in enumerate(rows):
            if not applies(variable, {"age": age}, gc[i], passported[i]):
                continue
            # Housing Benefit takes Pension Credit's capital for a savings
            # credit only award (HB (SPC) Regs 2006 reg. 27(6)).
            down = round_down or (
                variable == "housing_benefit_assessable_capital"
                and savings_credit_only[i]
            )
            share_pence = (9 * shares + (0 if down else 5)) // 10
            lisa_pence = lisa if age >= 60 else (3 * lisa + (0 if down else 2)) // 4
            expected = (savings + share_pence + lisa_pence) / 100
            # The model stores float32, which holds every penny below 131,072.
            assert abs(values[variable][i] - expected) < 0.004, (
                variable,
                rows[i],
                values[variable][i],
                expected,
            )


def test_lifetime_isa_reformed_value_is_kept_as_stored():
    # This reform's value and the baseline's 0.195 are the same float32,
    # but the reform deliberately values the ISA below the half penny.
    class lifetime_isa_countable_capital(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR_PERIOD

        def formula(person, period, parameters):
            return person.filled_array(0.19499999)

    class ReplaceLifetimeISA(Reform):
        def apply(self):
            self.update_variable(lifetime_isa_countable_capital)

    sim = Simulation(
        situation=whole_penny_situation([(0, 0, 26, 30)]),
        reform=ReplaceLifetimeISA,
    )
    assert abs(sim.calculate("uc_assessable_capital", YEAR)[0] - 0.19) < 0.004


def test_lifetime_isa_baseline_formula_uses_reformed_parameters():
    sim = Simulation(
        situation=whole_penny_situation([(0, 0, 26, 30)]),
        reform={"gov.hmrc.isa.lifetime.withdrawal_charge": {str(YEAR): 0.5}},
    )
    assert abs(sim.calculate("uc_assessable_capital", YEAR)[0] - 0.13) < 0.004


@pytest.mark.parametrize("via_holder", [False, True])
def test_lifetime_isa_input_set_after_construction_is_preserved(via_holder):
    sim = Simulation(situation=whole_penny_situation([(0, 0, 26, 30)]))
    # Cache the formula first: a later equal-valued input still has input
    # provenance, including when the caller uses Holder.set_input directly.
    sim.calculate("lifetime_isa_countable_capital", YEAR)
    if via_holder:
        from policyengine_core import periods

        sim.get_holder("lifetime_isa_countable_capital").set_input(
            periods.period(YEAR), np.array([0.195])
        )
    else:
        sim.set_input("lifetime_isa_countable_capital", YEAR, np.array([0.195]))
    assert abs(sim.calculate("uc_assessable_capital", YEAR)[0] - 0.19) < 0.004


def test_lifetime_isa_input_for_another_period_does_not_replace_the_formula():
    situation = whole_penny_situation([(0, 0, 26, 30)])
    situation["people"]["p0"]["lifetime_isa_countable_capital"] = {YEAR - 1: 0.195}
    sim = Simulation(situation=situation)
    # The previous year's supplied value cannot suppress this year's exact
    # baseline valuation of 75% of 0.26, rounded nearest to 0.20.
    assert abs(sim.calculate("uc_assessable_capital", YEAR)[0] - 0.20) < 0.004


@pytest.mark.parametrize("inherited", [False, True])
def test_lifetime_isa_input_is_preserved_on_its_visible_branch(inherited):
    situation = whole_penny_situation([(0, 0, 26, 30)])
    if inherited:
        situation["people"]["p0"]["lifetime_isa_countable_capital"] = {YEAR: 0.195}
    sim = Simulation(situation=situation)
    branch = sim.get_branch("entered_lisa")
    if not inherited:
        branch.set_input("lifetime_isa_countable_capital", YEAR, np.array([0.195]))
    assert abs(branch.calculate("uc_assessable_capital", YEAR)[0] - 0.19) < 0.004
    expected_main = 0.19 if inherited else 0.20
    assert abs(sim.calculate("uc_assessable_capital", YEAR)[0] - expected_main) < 0.004


def lisa_mask_reform():
    """A reform that keeps the baseline LISA formula and only adds a
    ``defined_for`` mask, so the formula identity check still passes."""

    class lisa_is_counted(Variable):
        value_type = bool
        entity = Person
        definition_period = YEAR_PERIOD
        default_value = False
        label = "Lifetime ISA counted as capital"

    class lifetime_isa_countable_capital(Variable):
        defined_for = "lisa_is_counted"

    class MaskLifetimeISA(Reform):
        def apply(self):
            self.add_variable(lisa_is_counted)
            self.update_variable(lifetime_isa_countable_capital)

    return MaskLifetimeISA


def test_lifetime_isa_exact_valuation_respects_a_defined_for_mask():
    # Two units hold 0.26 each. Only p1's ISA is counted: Core stores 0 for
    # p0, so p0 must have no capital, and p1 must be valued as without the
    # mask (0.195, to the penny under each programme's rule).
    situation = whole_penny_situation([(0, 0, 26, 30), (0, 0, 26, 30)])
    unmasked = Simulation(situation=situation)
    masked = Simulation(situation=situation, reform=lisa_mask_reform())
    # The reform adds the mask, so the shared situation can't supply it.
    masked.set_input("lisa_is_counted", YEAR, np.array([False, True]))
    assert list(masked.calculate("lifetime_isa_countable_capital", YEAR)) == [
        0,
        pytest.approx(0.195),
    ]
    assert abs(unmasked.calculate("uc_assessable_capital", YEAR)[0] - 0.20) < 0.004
    for variable in PROGRAMMES:
        before = np.asarray(unmasked.calculate(variable, YEAR), dtype=float)
        after = np.asarray(masked.calculate(variable, YEAR), dtype=float)
        assert abs(after[0]) < 0.004, (variable, after)
        assert abs(after[1] - before[1]) < 0.004, (variable, before, after)


def test_a_lifetime_isa_masked_for_everyone_runs_no_formula():
    # Core runs no formula when the mask applies to nobody, so a dependency
    # only applicable people need is never calculated. A balance formula
    # that raises shows whether the exact valuation calculates it anyway.
    class lifetime_isa_balance(Variable):
        def formula(person, period, parameters):
            raise AssertionError("A masked Lifetime ISA balance was calculated")

    mask = lisa_mask_reform()

    class MaskWithUnavailableBalance(Reform):
        def apply(self):
            mask.apply(self)
            self.update_variable(lifetime_isa_balance)

    without_lisa = Simulation(situation=whole_penny_situation([(1_599_981, 0, 0, 30)]))
    situation = whole_penny_situation([(1_599_981, 0, 0, 30)])
    del situation["people"]["p0"]["lifetime_isa_balance"]
    sim = Simulation(situation=situation, reform=MaskWithUnavailableBalance)
    assert list(sim.calculate("lifetime_isa_countable_capital", YEAR)) == [0]
    for variable in PROGRAMMES:
        before = without_lisa.calculate(variable, YEAR)[0]
        after = sim.calculate(variable, YEAR)[0]
        assert abs(after - before) < 0.004, (variable, before, after)
    assert abs(sim.calculate("uc_assessable_capital", YEAR)[0] - 15_999.81) < 0.004


def test_a_masked_lifetime_isa_leaves_universal_credit_eligibility():
    # 15,999.81 of savings is within the 16,000 limit. A counted 0.26 ISA
    # (0.195, rounded to 0.20) would take it to 16,000.01; masked, it adds
    # nothing.
    sim = Simulation(
        situation=whole_penny_situation([(1_599_981, 0, 26, 30)]),
        reform=lisa_mask_reform(),
    )
    assert abs(sim.calculate("uc_assessable_capital", YEAR)[0] - 15_999.81) < 0.004
    assert sim.calculate("is_uc_eligible", YEAR)[0]
    sim = Simulation(
        situation=whole_penny_situation([(1_599_981, 0, 26, 30)]),
        reform=lisa_mask_reform(),
    )
    sim.set_input("lisa_is_counted", YEAR, np.array([True]))
    assert abs(sim.calculate("uc_assessable_capital", YEAR)[0] - 16_000.01) < 0.004
    assert not sim.calculate("is_uc_eligible", YEAR)[0]
