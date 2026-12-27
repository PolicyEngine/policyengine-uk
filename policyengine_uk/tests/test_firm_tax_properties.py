"""Property-based tests of the firm taxes, for any firm in 2023-24 to 2026-27.

1. Corporation tax bounds and smoothness. For taxable profits p of 0 to £5m
   and 0 to 10 associated companies, the tax is between 19% and 25% of p,
   never negative, and nil for a loss. For any rise d > 0 in profits, the tax
   rises by between 0 and 26.5% of d: it never falls and has no cliff
   (CTA 2010 ss.18A-18N).
2. Marginal relief bounds. With n associated companies the relief is between
   0 and 3/200 x (250,000 - 50,000) / (n + 1) = 3,000 / (n + 1), and nil once
   augmented profits reach the upper limit of 250,000 / (n + 1) (CTA 2010
   ss.18B and 18D).
3. Employment Allowance. The allowance is between 0 and the lesser of the
   year's maximum (£5,000 to 2024-25, £10,500 from 2025-26) and the employer's
   secondary Class 1 liabilities before it; contributions after the allowance
   are those before less the allowance, and never negative (NICA 2014 s.1).
4. Annual investment allowance. The allowance is never above the firm's share
   of the £1,000,000 limit, nor above its qualifying spend, pool by pool and in
   total (CAA 2001 ss.38A and 51A).
5. Apprenticeship levy. The levy equals max(0, 0.5% x pay bill - 15,000 x the
   firm's share of the allowance), computed here in exact arithmetic, and never
   falls as the pay bill rises (FA 2016 ss.99-101).
6. Firms do not affect each other. A firm's taxes in a vector of random firms
   equal its taxes computed alone. Every firm YAML test gives one firm per
   value, so this guards that route.

Each example is one vector of firms in one year. Building a simulation takes
about a second, so the tests reuse two simulations, one of 16 firms and one of
a single firm: each example sets every input and clears the calculated values,
and the helper reads the inputs back. Comparisons allow float32 rounding: the
model stores values as float32.
"""

from fractions import Fraction

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEARS = [2023, 2024, 2025, 2026]
# Inputs are set from the year before the first, which the 2023-24 and
# 2024-25 Employment Allowance test of the previous year's liabilities reads.
INPUT_YEARS = [2022] + YEARS
PAIRS = 8
FIRMS = 2 * PAIRS
PROPERTY_SETTINGS = settings(
    max_examples=25,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)

# CTA 2010 s.18B and s.18D, with the rates first set for the financial year
# 2023 by Finance Act 2021 ss.6-7: small profits rate 19%, main rate 25%,
# standard fraction 3/200, lower limit £50,000 and upper limit £250,000, each
# limit divided by one plus the number of associated companies.
SMALL_PROFITS_RATE = Fraction(19, 100)
MAIN_RATE = Fraction(25, 100)
STANDARD_FRACTION = Fraction(3, 200)
LOWER_LIMIT = 50_000
UPPER_LIMIT = 250_000
# The marginal rate between the limits: main rate plus the standard fraction.
BAND_RATE = MAIN_RATE + STANDARD_FRACTION
# NICA 2014 s.1(2)(a): £5,000 from 2022-23 (SI 2022/364), £10,500 from
# 2025-26 (National Insurance Contributions (Secondary Class 1 Contributions)
# Act 2025 s.3).
EMPLOYMENT_ALLOWANCE = {2023: 5_000, 2024: 5_000, 2025: 10_500, 2026: 10_500}
# CAA 2001 s.51A(5), as substituted by Finance (No. 2) Act 2023 s.8.
AIA_LIMIT = 1_000_000
# FA 2016 s.99(5) and (6): levy allowance £15,000, relevant percentage 0.5%.
LEVY_RATE = Fraction(1, 200)
LEVY_ALLOWANCE = 15_000

# Every input the tests set, with the value a test that does not draw it uses.
DEFAULTS = {
    "firm_legal_form": "COMPANY",
    "firm_taxable_trading_profit": 0.0,
    "firm_n_associated_companies": 0,
    "firm_paybill": 0.0,
    "firm_employees": 0,
    "firm_claims_employment_allowance": True,
    "firm_apprenticeship_levy_allowance_share": 1.0,
    "firm_aia_share": 1.0,
    "firm_capex_main_pool_new": 0.0,
    "firm_capex_main_pool_new_for_leasing": 0.0,
    "firm_capex_main_pool_used": 0.0,
    "firm_capex_special_rate_new": 0.0,
    "firm_capex_special_rate_used": 0.0,
}
CAPEX = [name for name in DEFAULTS if name.startswith("firm_capex_")]


def situation(firms):
    return {
        "firms": {
            f"firm_{i}": {
                name: {year: value for year in INPUT_YEARS}
                for name, value in DEFAULTS.items()
            }
            for i in range(firms)
        }
    }


@pytest.fixture(scope="module")
def sims(cloned_uk_tax_benefit_system):
    return Simulation(situation=situation(FIRMS)), Simulation(situation=situation(1))


def as_array(values):
    if hasattr(values, "decode_to_str"):
        return values.decode_to_str()
    return np.asarray(values)


def run(sim, year, inputs, variables):
    """Set every input in every year, clear calculated values and return the
    variables for ``year`` as float64. Inputs not given take DEFAULTS."""
    count = len(next(iter(inputs.values())))
    arrays = {}
    for name, default in DEFAULTS.items():
        values = inputs.get(name, [default] * count)
        if isinstance(default, str):
            arrays[name] = np.array(values)
        elif isinstance(default, bool):
            arrays[name] = np.array(values, dtype=bool)
        elif isinstance(default, int):
            arrays[name] = np.array(values, dtype=np.int32)
        else:
            arrays[name] = np.array(values, dtype=np.float32)
    for name, values in arrays.items():
        for input_year in INPUT_YEARS:
            sim.set_input(name, input_year, values)
    sim.reset_calculations()
    for name, values in arrays.items():
        assert (as_array(sim.calculate(name, year)) == values).all(), name
    return {
        variable: np.asarray(sim.calculate(variable, year)).astype(np.float64)
        for variable in variables
    }


def tolerance(*amounts):
    # float32 has a 24-bit significand: a few ulps of the largest amount
    # involved, plus a penny.
    return 0.01 + 4e-7 * max(abs(float(a)) for a in amounts)


def exact(x):
    return Fraction(float(x))


years = st.sampled_from(YEARS)
associated = st.integers(0, 10)


def amount(high, near=()):
    return st.one_of(
        st.floats(0, high, allow_nan=False, allow_infinity=False),
        st.integers(0, int(high)).map(float),
        st.sampled_from([0.0, *near]),
    )


@st.composite
def profit_firms(draw):
    """A company's associated companies and taxable profits, near its limits
    or anywhere from a £1m loss to £5m."""
    n = draw(associated)
    lower = LOWER_LIMIT / (n + 1)
    upper = UPPER_LIMIT / (n + 1)
    profit = draw(
        st.one_of(
            st.floats(-1_000_000, 5_000_000, allow_nan=False, allow_infinity=False),
            st.integers(-1_000_000, 5_000_000).map(float),
            st.sampled_from([0.0, lower, lower + 1, upper - 1, upper, upper + 1]),
        )
    )
    return n, profit


steps = st.one_of(
    st.floats(0.01, 1_000_000, allow_nan=False, allow_infinity=False),
    st.integers(1, 1_000_000).map(float),
)


@PROPERTY_SETTINGS
@given(
    years, st.lists(st.tuples(profit_firms(), steps), min_size=PAIRS, max_size=PAIRS)
)
def test_corporation_tax_bounds_and_smoothness(sims, year, drawn):
    firms, step = zip(*drawn)
    n, profit = zip(*firms)
    raised = [p + d for p, d in zip(profit, step)]
    values = run(
        sims[0],
        year,
        {
            "firm_n_associated_companies": list(n) * 2,
            "firm_taxable_trading_profit": list(profit) + raised,
        },
        ["firm_taxable_trading_profit", "corporation_tax"],
    )
    profits = values["firm_taxable_trading_profit"]
    tax = values["corporation_tax"]
    for i in range(FIRMS):
        p, t = profits[i], tax[i]
        tol = tolerance(p, t)
        assert t >= 0, (i, p, t)
        if p <= 0:
            assert t == 0, (i, p, t)
        else:
            low = float(SMALL_PROFITS_RATE * exact(p))
            high = float(MAIN_RATE * exact(p))
            assert low - tol <= t <= high + tol, (i, p, t, low, high)
    for i in range(PAIRS):
        j = i + PAIRS
        rise = tax[j] - tax[i]
        d = profits[j] - profits[i]
        tol = tolerance(profits[j], tax[j])
        assert d >= 0
        assert -tol <= rise <= float(BAND_RATE * exact(d)) + tol, (
            profits[i],
            profits[j],
            tax[i],
            tax[j],
        )


@PROPERTY_SETTINGS
@given(years, st.lists(profit_firms(), min_size=FIRMS, max_size=FIRMS))
def test_marginal_relief_bounds(sims, year, firms):
    n, profit = zip(*firms)
    values = run(
        sims[0],
        year,
        {
            "firm_n_associated_companies": list(n),
            "firm_taxable_trading_profit": list(profit),
        },
        ["firm_taxable_trading_profit", "firm_marginal_relief"],
    )
    profits = values["firm_taxable_trading_profit"]
    relief = values["firm_marginal_relief"]
    for i in range(FIRMS):
        divisor = n[i] + 1
        cap = float(STANDARD_FRACTION * (UPPER_LIMIT - LOWER_LIMIT) / divisor)
        tol = tolerance(profits[i], UPPER_LIMIT)
        assert -tol <= relief[i] <= cap + tol, (i, n[i], profits[i], relief[i])
        # Relief is 3/200 of the distance below the upper limit, so one float32
        # rounding of profits at the limit leaves at most a fraction of a penny.
        if exact(profits[i]) >= Fraction(UPPER_LIMIT, divisor):
            assert relief[i] <= tol, (i, n[i], profits[i], relief[i])


@PROPERTY_SETTINGS
@given(
    years,
    st.lists(
        st.tuples(
            amount(2_000_000, near=[9_100.0, 45_332.0, 75_000.0, 5_000.0]),
            st.integers(0, 50),
            st.booleans(),
        ),
        min_size=FIRMS,
        max_size=FIRMS,
    ),
)
def test_employment_allowance_bounds(sims, year, firms):
    paybill, employees, claims = zip(*firms)
    values = run(
        sims[0],
        year,
        {
            "firm_paybill": list(paybill),
            "firm_employees": list(employees),
            "firm_claims_employment_allowance": list(claims),
        },
        [
            "firm_employer_ni_before_allowance",
            "employment_allowance",
            "firm_employer_ni",
        ],
    )
    before = values["firm_employer_ni_before_allowance"]
    allowance = values["employment_allowance"]
    after = values["firm_employer_ni"]
    for i in range(FIRMS):
        tol = tolerance(before[i], paybill[i])
        cap = min(EMPLOYMENT_ALLOWANCE[year], before[i])
        assert -tol <= allowance[i] <= cap + tol, (i, before[i], allowance[i])
        assert abs(after[i] - (before[i] - allowance[i])) <= tol
        assert after[i] >= -tol, (i, before[i], allowance[i], after[i])
        if not claims[i]:
            assert allowance[i] == 0


@PROPERTY_SETTINGS
@given(
    years,
    st.lists(
        st.tuples(
            st.sampled_from(["COMPANY", "SOLE_TRADER"]),
            st.one_of(st.just(1.0), st.floats(0, 1)),
            st.tuples(
                *[amount(1_500_000, near=[AIA_LIMIT / 2, AIA_LIMIT])] * len(CAPEX)
            ),
        ),
        min_size=FIRMS,
        max_size=FIRMS,
    ),
)
def test_annual_investment_allowance_bounds(sims, year, firms):
    legal_form, share, spend = zip(*firms)
    inputs = {
        "firm_legal_form": list(legal_form),
        "firm_aia_share": list(share),
    }
    for k, name in enumerate(CAPEX):
        inputs[name] = [s[k] for s in spend]
    pools = [
        "firm_aia_special_rate_used",
        "firm_aia_special_rate_new",
        "firm_aia_main_pool_used",
        "firm_aia_main_pool_new",
    ]
    values = run(
        sims[0],
        year,
        inputs,
        CAPEX + ["firm_aia_share", "firm_annual_investment_allowance"] + pools,
    )
    for i in range(FIRMS):
        limit = AIA_LIMIT * values["firm_aia_share"][i]
        capex = {name: values[name][i] for name in CAPEX}
        aia = {name: values[name][i] for name in pools}
        total = values["firm_annual_investment_allowance"][i]
        spend_total = sum(capex.values())
        tol = tolerance(AIA_LIMIT, spend_total)
        assert all(value >= -tol for value in aia.values()), (i, aia)
        assert abs(total - sum(aia.values())) <= tol, (i, total, aia)
        assert total <= limit + tol, (i, total, limit)
        assert total <= spend_total + tol, (i, total, capex)
        special = capex["firm_capex_special_rate_used"]
        special += capex["firm_capex_special_rate_new"]
        main_new = capex["firm_capex_main_pool_new"]
        main_new += capex["firm_capex_main_pool_new_for_leasing"]
        assert aia["firm_aia_special_rate_used"] <= (
            capex["firm_capex_special_rate_used"] + tol
        )
        assert aia["firm_aia_main_pool_used"] <= (
            capex["firm_capex_main_pool_used"] + tol
        )
        assert aia["firm_aia_main_pool_new"] <= main_new + tol
        assert (
            aia["firm_aia_special_rate_used"] + aia["firm_aia_special_rate_new"]
            <= special + tol
        )


@PROPERTY_SETTINGS
@given(
    years,
    st.lists(
        st.tuples(
            amount(20_000_000, near=[3_000_000.0, 3_000_001.0]),
            st.one_of(st.just(1.0), st.just(0.0), st.floats(0, 1)),
            steps,
        ),
        min_size=PAIRS,
        max_size=PAIRS,
    ),
)
def test_apprenticeship_levy_matches_exact_formula_and_rises(sims, year, firms):
    paybill, share, step = zip(*firms)
    values = run(
        sims[0],
        year,
        {
            "firm_paybill": list(paybill) + [p + d for p, d in zip(paybill, step)],
            "firm_apprenticeship_levy_allowance_share": list(share) * 2,
        },
        [
            "firm_paybill",
            "firm_apprenticeship_levy_allowance_share",
            "apprenticeship_levy",
        ],
    )
    paybills = values["firm_paybill"]
    shares = values["firm_apprenticeship_levy_allowance_share"]
    levy = values["apprenticeship_levy"]
    for i in range(FIRMS):
        expected = max(
            LEVY_RATE * exact(paybills[i]) - LEVY_ALLOWANCE * exact(shares[i]), 0
        )
        tol = tolerance(LEVY_RATE * paybills[i], LEVY_ALLOWANCE)
        assert abs(levy[i] - float(expected)) <= tol, (
            i,
            paybills[i],
            shares[i],
            levy[i],
            float(expected),
        )
    for i in range(PAIRS):
        j = i + PAIRS
        tol = tolerance(LEVY_RATE * paybills[j], LEVY_ALLOWANCE)
        assert levy[j] >= levy[i] - tol, (paybills[i], paybills[j], levy[i], levy[j])


TAXES = [
    "corporation_tax",
    "firm_marginal_relief",
    "firm_employer_ni",
    "employment_allowance",
    "apprenticeship_levy",
    "firm_annual_investment_allowance",
    "firm_tax",
]


@st.composite
def random_firms(draw):
    n, profit = draw(profit_firms())
    return {
        "firm_legal_form": draw(st.sampled_from(["COMPANY", "SOLE_TRADER"])),
        "firm_n_associated_companies": n,
        "firm_taxable_trading_profit": profit,
        "firm_paybill": draw(amount(5_000_000, near=[3_000_000.0])),
        "firm_employees": draw(st.integers(0, 100)),
        "firm_claims_employment_allowance": draw(st.booleans()),
        "firm_capex_main_pool_new": draw(amount(1_500_000)),
        "firm_capex_main_pool_new_for_leasing": draw(amount(1_500_000)),
        "firm_capex_special_rate_used": draw(amount(1_500_000)),
    }


@PROPERTY_SETTINGS
@given(
    years,
    st.lists(random_firms(), min_size=FIRMS, max_size=FIRMS),
    st.integers(0, FIRMS - 1),
)
def test_firms_do_not_affect_each_other(sims, year, firms, index):
    vector, single = sims
    together = run(
        vector,
        year,
        {name: [firm[name] for firm in firms] for name in firms[0]},
        TAXES,
    )
    alone = run(
        single,
        year,
        {name: [value] for name, value in firms[index].items()},
        TAXES,
    )
    for variable in TAXES:
        assert together[variable][index] == pytest.approx(
            alone[variable][0], abs=tolerance(alone[variable][0])
        ), (variable, firms[index])
