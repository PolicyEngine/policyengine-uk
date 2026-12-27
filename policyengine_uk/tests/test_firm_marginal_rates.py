"""Marginal rate tests of corporation tax, employer National Insurance and the
apprenticeship levy, against rates written here from the law rather than read
from the model's parameters.

Each simulation holds a vector of firms whose profits or pay bill rise in
£1,000 steps, so that float32 rounding does not blur the slope. A slope check
divides the change in tax over one step by the step, for steps on one side of
a limit. A continuity check compares the tax at the limit with the tax £1
either side, and allows the rate on that £1 plus a penny.

Corporation tax (CTA 2010 ss.18A-18N, with the rates first set for the
financial year 2023 by Finance Act 2021 ss.6-7) is checked
for the financial years 2023 to 2026, the years enacted so far: 19% up to the
lower limit, the main rate plus the standard fraction (25% + 3/200 = 26.5%)
between the limits and 25% above, with both limits divided by one plus the
number of associated companies. The financial year 2022 has one rate of 19%.

Employer National Insurance (SSCBA 1992 s.9; NICA 2014 s.1) and the
apprenticeship levy (FA 2016 ss.99-101) are checked for 2023-24 to 2026-27.
2022-23, with its 15.05% rate to 5 November 2022, is left out.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

STEP = 1_000
# A penny, plus float32 rounding of the amounts in a step of a few £100,000.
STEP_TOLERANCE = 0.05

# CTA 2010 s.18A and s.18B, with the rates first set for the financial year
# 2023 by Finance Act 2021 s.6(2)(b) (main rate 25%) and s.7(2) (small
# profits rate 19%, standard fraction 3/200).
# https://www.legislation.gov.uk/ukpga/2021/26/section/6
# https://www.legislation.gov.uk/ukpga/2021/26/section/7
# https://www.legislation.gov.uk/ukpga/2010/4/section/18B
SMALL_PROFITS_RATE = 0.19
MAIN_RATE = 0.25
STANDARD_FRACTION = 3 / 200
BAND_RATE = MAIN_RATE + STANDARD_FRACTION
# CTA 2010 s.18D(2)-(3): the limits, each divided by one plus the number of
# associated companies.
# https://www.legislation.gov.uk/ukpga/2010/4/section/18D
LOWER_LIMIT = 50_000
UPPER_LIMIT = 250_000
# Finance Act 2021 s.6(2)(a): 19% for the financial year 2022, with no small
# profits rate or marginal relief.
FY2022_RATE = 0.19
CT_YEARS = [2023, 2024, 2025, 2026]
ASSOCIATED = [0, 1, 3]

# SSCBA 1992 s.9(2): the secondary percentage, 13.8% from 6 November 2022
# (Health and Social Care Levy (Repeal) Act 2022 s.2) and 15% from 6 April
# 2025 (National Insurance Contributions (Secondary Class 1 Contributions) Act
# 2025 s.1).
SECONDARY_RATE = {2023: 0.138, 2024: 0.138, 2025: 0.15, 2026: 0.15}
# SI 2001/1004 reg 11(3A)(b): the secondary threshold where the earnings
# period is a year, £9,100 to 2024-25 and £5,000 from 2025-26 (National
# Insurance Contributions (Secondary Class 1 Contributions) Act 2025 s.2).
SECONDARY_THRESHOLD = {2023: 9_100, 2024: 9_100, 2025: 5_000, 2026: 5_000}
# NICA 2014 s.1(2)(a): £5,000 from 2022-23 (SI 2022/364), £10,500 from
# 2025-26 (National Insurance Contributions (Secondary Class 1 Contributions)
# Act 2025 s.3).
EMPLOYMENT_ALLOWANCE = {2023: 5_000, 2024: 5_000, 2025: 10_500, 2026: 10_500}
NI_YEARS = [2023, 2024, 2025, 2026]
# FA 2016 s.99(5) and (6): 0.5% of the pay bill less a £15,000 allowance, so
# the levy starts at a pay bill of £3,000,000.
LEVY_RATE = 0.005
LEVY_ALLOWANCE = 15_000
LEVY_START = LEVY_ALLOWANCE / LEVY_RATE


def exhaustion_point(year):
    """The pay bill of one employee at which secondary contributions reach the
    Employment Allowance."""
    return (
        SECONDARY_THRESHOLD[year] + EMPLOYMENT_ALLOWANCE[year] / (SECONDARY_RATE[year])
    )


def simulate(firms, years):
    """One simulation of a firm per dict of inputs, the same in every year."""
    return Simulation(
        situation={
            "firms": {
                f"firm_{i}": {
                    name: {year: value for year in years}
                    for name, value in inputs.items()
                }
                for i, inputs in enumerate(firms)
            }
        }
    )


def values(sim, variable, year):
    return np.asarray(sim.calculate(variable, year)).astype(np.float64)


# Corporation tax


def lower(n):
    return LOWER_LIMIT / (n + 1)


def upper(n):
    return UPPER_LIMIT / (n + 1)


def profit_grid(n):
    """Profits from 0 to 400,000 / (n + 1) in steps of 1,000 / (n + 1), which
    puts both limits on the grid and keeps every step on one side of them."""
    step = STEP / (n + 1)
    return [k * step for k in range(401)]


def near_limits(n):
    return [lower(n) - 1, lower(n) + 1, upper(n) - 1, upper(n) + 1]


@pytest.fixture(scope="module")
def ct(cloned_uk_tax_benefit_system):
    """Profits for 0, 1 and 3 associated companies, in FY2022 to FY2026."""
    firms, index = [], {}
    for n in ASSOCIATED:
        for profit in profit_grid(n) + near_limits(n):
            index[(n, profit)] = len(firms)
            firms.append(
                {
                    "firm_taxable_trading_profit": profit,
                    "firm_n_associated_companies": n,
                }
            )
    return simulate(firms, [2022] + CT_YEARS), index


def at(ct, variable, year, n, profits):
    sim, index = ct
    result = values(sim, variable, year)
    return np.array([result[index[(n, p)]] for p in profits])


def ct_rate(n, low, high):
    """The marginal rate on profits from ``low`` to ``high``, which lie on one
    side of each limit."""
    if high <= lower(n):
        return SMALL_PROFITS_RATE
    if low >= upper(n):
        return MAIN_RATE
    assert lower(n) <= low and high <= upper(n)
    return BAND_RATE


@pytest.mark.parametrize("n", ASSOCIATED)
@pytest.mark.parametrize("year", CT_YEARS)
def test_corporation_tax_slopes(ct, year, n):
    # 19% to the lower limit, 26.5% between the limits, 25% above, whatever
    # the number of associated companies.
    profits = profit_grid(n)
    tax = at(ct, "corporation_tax", year, n, profits)
    step = profits[1]
    for k in range(len(profits) - 1):
        rate = ct_rate(n, profits[k], profits[k + 1])
        rise = tax[k + 1] - tax[k]
        assert rise == pytest.approx(rate * step, abs=STEP_TOLERANCE), (
            profits[k],
            rate,
            rise / step,
        )


@pytest.mark.parametrize("year", CT_YEARS)
def test_corporation_tax_at_the_limits(ct, year):
    # 19% x 50,000 = 9,500; 25% x 250,000 = 62,500.
    assert at(ct, "corporation_tax", year, 0, [LOWER_LIMIT, UPPER_LIMIT]) == (
        pytest.approx([9_500, 62_500], abs=0.01)
    )


@pytest.mark.parametrize("n", ASSOCIATED)
@pytest.mark.parametrize("year", CT_YEARS)
def test_corporation_tax_is_continuous_at_the_limits(ct, year, n):
    # At the lower limit the tax is all at the small profits rate, and at the
    # upper limit all at the main rate.
    for limit, below, above, tax_at_limit in [
        (lower(n), SMALL_PROFITS_RATE, BAND_RATE, SMALL_PROFITS_RATE * lower(n)),
        (upper(n), BAND_RATE, MAIN_RATE, MAIN_RATE * upper(n)),
    ]:
        tax_below, tax_at, tax_above = at(
            ct, "corporation_tax", year, n, [limit - 1, limit, limit + 1]
        )
        assert tax_at == pytest.approx(tax_at_limit, abs=0.01), limit
        assert 0 <= tax_at - tax_below <= below + 0.01, (limit, tax_below, tax_at)
        assert 0 <= tax_above - tax_at <= above + 0.01, (limit, tax_at, tax_above)


@pytest.mark.parametrize("n", ASSOCIATED)
@pytest.mark.parametrize("year", CT_YEARS)
def test_marginal_relief_between_the_limits(ct, year, n):
    # CTA 2010 s.18B: 3/200 x (upper limit - augmented profits) when augmented
    # profits are above the lower limit and not above the upper limit, with
    # taxable total profits equal to augmented profits here.
    profits = profit_grid(n) + near_limits(n)
    relief = at(ct, "firm_marginal_relief", year, n, profits)
    for p, r in zip(profits, relief):
        in_band = lower(n) < p < upper(n)
        expected = STANDARD_FRACTION * (upper(n) - p) if in_band else 0
        assert r == pytest.approx(expected, abs=0.01), (p, r, expected)


def test_financial_year_2022_has_one_rate(ct):
    # 19% below, between and above where the FY2023 limits fall.
    for profit in [40_000, 150_000, 300_000]:
        low, high = at(ct, "corporation_tax", 2022, 0, [profit, profit + STEP])
        assert high - low == pytest.approx(FY2022_RATE * STEP, abs=STEP_TOLERANCE)
    profits = profit_grid(0)
    assert at(ct, "firm_marginal_relief", 2022, 0, profits) == pytest.approx(0)


@pytest.mark.parametrize("n", ASSOCIATED)
@pytest.mark.parametrize("year", CT_YEARS)
def test_average_rate_rises_from_19_to_25_percent(ct, year, n):
    profits = np.array(profit_grid(n)[1:])
    average = at(ct, "corporation_tax", year, n, profits) / profits
    assert (np.diff(average) >= -1e-6).all()
    assert (average >= SMALL_PROFITS_RATE - 1e-6).all()
    assert (average <= MAIN_RATE + 1e-6).all()
    assert average[profits >= upper(n)] == pytest.approx(MAIN_RATE, abs=1e-6)


# Employer National Insurance


def pay_grid(top):
    return [float(k * STEP) for k in range(top // STEP + 1)]


THRESHOLD_POINTS = sorted(
    {t + d for t in SECONDARY_THRESHOLD.values() for d in (-1, 0, 1)}
)
EXHAUSTION_POINTS = sorted(
    {exhaustion_point(year) + d for year in NI_YEARS for d in (-1, 0, 1)}
)
NO_CLAIM_PAY = pay_grid(30_000) + THRESHOLD_POINTS
CLAIM_PAY = pay_grid(150_000) + EXHAUSTION_POINTS


@pytest.fixture(scope="module")
def employer(cloned_uk_tax_benefit_system):
    """One employee, without and with the Employment Allowance. The inputs are
    also given for 2022-23, as the previous year's liabilities limit the
    allowance in 2023-24 and 2024-25."""
    firms = [
        {
            "firm_employees": 1,
            "firm_paybill": pay,
            "firm_claims_employment_allowance": claims,
        }
        for claims, pays in [(False, NO_CLAIM_PAY), (True, CLAIM_PAY)]
        for pay in pays
    ]
    return simulate(firms, [2022] + NI_YEARS)


def employer_ni(employer, year, claims):
    ni = values(employer, "firm_employer_ni", year)
    split = len(NO_CLAIM_PAY)
    pays = CLAIM_PAY if claims else NO_CLAIM_PAY
    return dict(zip(pays, ni[split:] if claims else ni[:split]))


def check_kink(ni, grid, kink, rate):
    """Slope 0 on steps below ``kink``, ``rate`` on steps above, nil at
    ``kink`` and continuous there. The first point of the grid above ``kink``
    pins where the kink is."""
    first_above = min(p for p in grid if p > kink)
    assert ni[first_above] == pytest.approx(
        rate * (first_above - kink), abs=STEP_TOLERANCE
    )
    for low, high in zip(grid, grid[1:]):
        if low < kink < high:
            continue
        expected = 0 if high <= kink else rate * STEP
        assert ni[high] - ni[low] == pytest.approx(expected, abs=STEP_TOLERANCE), (
            low,
            (ni[high] - ni[low]) / STEP,
        )
    assert ni[kink] == pytest.approx(0, abs=0.02)
    assert abs(ni[kink] - ni[kink - 1]) <= 0.01
    assert 0 <= ni[kink + 1] - ni[kink] <= rate + 0.01


@pytest.mark.parametrize("year", NI_YEARS)
def test_employer_ni_without_the_allowance(employer, year):
    ni = employer_ni(employer, year, claims=False)
    check_kink(ni, pay_grid(30_000), SECONDARY_THRESHOLD[year], SECONDARY_RATE[year])


@pytest.mark.parametrize("year", NI_YEARS)
def test_employer_ni_with_the_allowance(employer, year):
    # Contributions stay nil until they reach the allowance, at a pay bill of
    # 9,100 + 5,000 / 13.8% (2023-24 and 2024-25) or 5,000 + 10,500 / 15% =
    # 75,000 (2025-26 and 2026-27), then rise at the full rate.
    ni = employer_ni(employer, year, claims=True)
    check_kink(ni, pay_grid(150_000), exhaustion_point(year), SECONDARY_RATE[year])


# Apprenticeship levy

LEVY_GRID = [float(p) for p in range(2_000_000, 4_000_001, STEP)]
LEVY_POINTS = [0.0, 500_000.0, LEVY_START - 1, LEVY_START + 1, 10_000_000.0]


@pytest.fixture(scope="module")
def levy(cloned_uk_tax_benefit_system):
    firms = [{"firm_employees": 1, "firm_paybill": pay} for pay in LEVY_GRID]
    firms += [{"firm_employees": 1, "firm_paybill": pay} for pay in LEVY_POINTS]
    return simulate(firms, NI_YEARS)


@pytest.mark.parametrize("year", NI_YEARS)
def test_apprenticeship_levy_slope(levy, year):
    result = values(levy, "apprenticeship_levy", year)
    by_pay = dict(zip(LEVY_GRID + LEVY_POINTS, result))
    check_kink(by_pay, LEVY_GRID, LEVY_START, LEVY_RATE)
    assert by_pay[0.0] == 0
    assert by_pay[500_000.0] == 0
    # 0.5% x 10,000,000 - 15,000 = 35,000.
    assert by_pay[10_000_000.0] == pytest.approx(
        LEVY_RATE * 10_000_000 - LEVY_ALLOWANCE, abs=0.01
    )
