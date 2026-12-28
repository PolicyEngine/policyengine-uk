"""Limits that follow the personal allowance and basic rate limit (#3585).

Income Tax Act 2007 s. 10(5A) makes the higher rate limit twice the personal
allowance plus the £100,000 at which it starts to fall. Section 13 charges
dividends at the dividend rates where they would otherwise be charged at the
basic, higher and additional rates, so dividends share the main limits.

The model's forecast of September CPI takes the allowance to £12,830 and the
basic rate limit to £38,500 in 2031-32, and to £13,910 and £41,900 in 2035-36.
The tests read those two from the parameters and work out the tax by hand
from 2 x 12,830 + 100,000 = £125,660 and 2 x 13,910 + 100,000 = £127,820.
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

INCOME_TAX = "gov.hmrc.income_tax."
PENSION, DIVIDENDS = "private_pension_income", "dividend_income"


@pytest.fixture(scope="module")
def parameters():
    return CountryTaxBenefitSystem().parameters


def limits(root, year):
    p = root(f"{year}-06-01").gov.hmrc.income_tax
    return (
        p.allowances.personal_allowance.amount,
        tuple(p.rates.uk.thresholds[1:3]),
        tuple(p.rates.dividends.thresholds[1:3]),
    )


def tax(year, people, region="LONDON", reform=None):
    """Income Tax of single people, one to a household."""
    sim = Simulation(
        situation=dict(
            people={
                f"p{i}": {
                    "age": {year: 45},
                    **{name: {year: value} for name, value in person.items()},
                }
                for i, person in enumerate(people)
            },
            benunits={f"b{i}": {"members": [f"p{i}"]} for i in range(len(people))},
            households={
                f"h{i}": {"members": [f"p{i}"], "region": {year: region}}
                for i in range(len(people))
            },
        ),
        reform=reform,
    )
    return np.asarray(sim.calculate("income_tax", year), dtype=float)


@pytest.mark.parametrize("year", range(2023, 2042))
def test_limits_follow_the_law_in_every_year(parameters, year):
    allowance, main, dividends = limits(parameters, year)
    assert main[1] == pytest.approx(2 * allowance + 100_000)
    assert dividends == pytest.approx(main)
    if year <= 2030:
        assert (allowance, main) == (12_570, (37_700, 125_140))
    else:
        assert allowance > 12_570 and main[0] > 37_700


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_additional_rate_starts_later_in_2031(parameters, region):
    """No allowance is left at £135,000: £38,500 at 20% is £7,700, £87,160 to
    £125,660 at 40% is £34,864 and £9,340 at 45% is £4,203. At £125,660 no pound
    bears 45%."""
    assert limits(parameters, 2031)[:2] == (12_830, (38_500, 125_660))
    assert tax(2031, [{PENSION: 135_000}, {PENSION: 125_660}], region) == (
        pytest.approx([46_767, 42_564], abs=0.02)
    )


def test_dividends_use_the_raised_basic_rate_limit(parameters):
    """Pension £20,000 and dividends £40,000.

    2031-32: £7,170 at 20% is £1,434. The £500 allowance and £30,830 at 10.75%
    (£3,314.225) reach £38,500, and £8,670 at 35.75% is £3,099.525.
    2035-36: £6,090 at 20% is £1,218, £35,310 at 10.75% is £3,795.825 and £4,190
    at 35.75% is £1,497.925."""
    person = {PENSION: 20_000, DIVIDENDS: 40_000}
    assert limits(parameters, 2035)[:2] == (13_910, (41_900, 127_820))
    # Scottish taxpayers' dividends bear UK rates at UK limits (s. 13(5)), so
    # the pension alone tells the two apart.
    for region in ("LONDON", "SCOTLAND"):
        both = tax(2031, [person, {PENSION: 20_000}], region)
        assert both[0] - both[1] == pytest.approx(6_413.75, abs=0.02)
    assert tax(2031, [person])[0] == pytest.approx(7_847.75, abs=0.02)
    assert tax(2035, [person])[0] == pytest.approx(6_511.75, abs=0.02)


def test_dividends_reach_the_additional_rate_at_the_main_limit():
    """2031-32, dividends of £135,000 alone: £500 free, £38,000 at 10.75%
    (£4,085), £87,160 at 35.75% (£31,159.70) and £9,340 at 39.35% (£3,675.29)."""
    assert tax(2031, [{DIVIDENDS: 135_000}])[0] == pytest.approx(38_919.99, abs=0.02)


def test_years_to_2030_keep_their_tax():
    """2030-31: £37,700 at 20%, £87,440 at 40% and £9,860 at 45%, and as above
    with the £12,570 allowance: £7,430, £500, £29,770 and £9,730."""
    people = [{PENSION: 135_000}, {PENSION: 20_000, DIVIDENDS: 40_000}, {}]
    expected = [46_953, 1_486 + 3_200.275 + 3_478.475, 0]
    assert tax(2030, people) == pytest.approx(expected, abs=0.02)


def test_a_reform_of_the_allowance_moves_the_limit_and_a_stated_limit_stays():
    dates = "2031-01-01.2040-12-31"
    allowance = {INCOME_TAX + "allowances.personal_allowance.amount": {dates: 20_000}}
    stated = {INCOME_TAX + "rates.uk[2].threshold": {dates: 110_000}}
    for reform, start in (
        (allowance, 140_000),
        (stated, 110_000),
        ({**allowance, **stated}, 110_000),
    ):
        p = Simulation(
            situation={"people": {"p": {}}}, reform=reform
        ).tax_benefit_system.parameters
        assert limits(p, 2033)[1][1] == start
        assert limits(p, 2033)[2] == limits(p, 2033)[1]
        # The £100 below the start bears 40% and the £100 above it 45%.
        ladder = [{PENSION: 145_000}, {PENSION: 145_100}, {PENSION: 145_200}]
        assert np.diff(tax(2033, ladder, reform=reform)) == pytest.approx(
            [45, 45], abs=0.05
        )


def test_an_infinite_taper_start_leaves_the_limit():
    reform = {
        INCOME_TAX + "allowances.personal_allowance.maximum_ANI": {
            "2026-01-01.2040-12-31": float("inf")
        }
    }
    p = Simulation(
        situation={"people": {"p": {}}}, reform=reform
    ).tax_benefit_system.parameters
    assert limits(p, 2035)[1][1] == 125_140
