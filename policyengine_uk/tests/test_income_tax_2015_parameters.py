"""2015-16 income tax parameters and the dividend tax credit (#2865).

Sources: ITA 2007 ss.8, 10(5) and 13 as at 6 April 2015; Finance
(No. 2) Act 2015 s.6(a); Finance Act 2016 ss.4(17) and 5(3), (5), (10).
https://www.legislation.gov.uk/ukpga/2007/3/section/10/2015-04-06
https://www.legislation.gov.uk/ukpga/2007/3/section/13/2015-04-06
https://www.legislation.gov.uk/ukpga/2015/33/section/6/enacted
https://www.legislation.gov.uk/ukpga/2016/24/section/4/enacted
https://www.legislation.gov.uk/ukpga/2016/24/section/5/enacted

The official 2015-16/2016-17 rates table independently lists these figures:
https://www.gov.uk/government/publications/tax-and-tax-credit-rates-and-thresholds-for-2016-17/tax-and-tax-credit-rates-and-thresholds-for-2016-17

Dividends in 2015-16 carried a tax credit of one-ninth, which was added to
the dividend and then taken off the tax (ITTOIA 2005 ss.397-398):
https://www.legislation.gov.uk/ukpga/2005/5/section/397/2015-04-06
https://www.legislation.gov.uk/ukpga/2005/5/section/398/2015-04-06
Raw parameters retain the actual April boundary. Processed model year Y
uses the fiscal-year value sampled at 30 April Y, including for January.
"""

from pathlib import Path

import numpy as np
import pytest
import yaml
from policyengine_core.parameters import Parameter

import policyengine_uk
from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.utils.income_tax_allocation import _context, step_5_tax

PARAMETER_DIR = Path(policyengine_uk.__file__).parent / "parameters/gov/hmrc/income_tax"


def raw_parameter(relative, bracket, field):
    """Read an unprocessed leaf using Core, as test_dividend_band_dates does."""
    file = PARAMETER_DIR / relative
    data = yaml.safe_load(file.read_text())
    if bracket is not None:
        data = data["brackets"][bracket][field]
    data["values"] = {str(date): value for date, value in data["values"].items()}
    return Parameter(f"historical_2015.{relative}.{bracket}.{field}", data=data)


@pytest.mark.parametrize(
    "relative,bracket,field,before,after",
    [
        ("rates/uk.yaml", 1, "threshold", 31_785, 32_000),
        ("allowances/personal_savings_allowance/basic.yaml", None, None, 0, 1_000),
        ("allowances/personal_savings_allowance/higher.yaml", None, None, 0, 500),
        ("allowances/personal_savings_allowance/additional.yaml", None, None, 0, 0),
        ("allowances/dividend_allowance.yaml", None, None, 0, 5_000),
        ("rates/dividends.yaml", 0, "rate", 0.1, 0.075),
        ("rates/dividends.yaml", 1, "rate", 0.325, 0.325),
        ("rates/dividends.yaml", 2, "rate", 0.375, 0.381),
        ("rates/dividends.yaml", 1, "threshold", 31_785, 32_000),
        ("rates/dividend_tax_credit.yaml", None, None, pytest.approx(1 / 9), 0),
    ],
    ids=[
        "UK-basic-limit",
        "PSA-basic",
        "PSA-higher",
        "PSA-additional",
        "dividend-allowance",
        "dividend-ordinary-rate",
        "dividend-upper-rate",
        "dividend-additional-rate",
        "dividend-upper-rate-start",
        "dividend-tax-credit",
    ],
)
def test_raw_parameters_change_on_6_april_2016(relative, bracket, field, before, after):
    raw = raw_parameter(relative, bracket, field)
    assert raw("2015-04-06") == before
    assert raw("2016-04-05") == before
    assert raw("2016-04-06") == after


@pytest.fixture(scope="module")
def system():
    return CountryTaxBenefitSystem()


@pytest.mark.parametrize(
    "year,basic_limit,savings_allowances",
    [
        (2015, 31_785, [0, 0, 0]),
        (2016, 32_000, [1_000, 500, 0]),
    ],
)
def test_processed_annual_parameters_preserve_both_tax_years(
    system, year, basic_limit, savings_allowances
):
    income_tax = system.parameters(f"{year}-01-01").gov.hmrc.income_tax
    assert income_tax.rates.uk.thresholds[1] == basic_limit
    psa = income_tax.allowances.personal_savings_allowance
    assert [psa.basic, psa.higher, psa.additional] == savings_allowances


def test_processed_2015_dividend_parameters_are_the_statutory_ones(system):
    # ITA 2007 ss. 8, 10(5) and 13. The fourth bracket is the model's own; it
    # starts at 10 million and keeps the additional rate.
    income_tax = system.parameters("2015-01-01").gov.hmrc.income_tax
    assert income_tax.rates.dividends.rates == [0.1, 0.325, 0.375, 0.375]
    assert income_tax.rates.dividends.thresholds == [0, 31_785, 150_000, 10_000_000]
    assert income_tax.rates.dividend_tax_credit == pytest.approx(1 / 9)
    assert income_tax.allowances.dividend_allowance == 0


def test_allowance_search_prices_2015_dividends_as_the_model_taxes_them():
    """The search for the share of allowances that gives the least tax works
    out the tax itself. It must take the tax credit off as the model does."""
    year = 2015
    incomes = [
        dict(employment_income=30_000, dividend_income=30_000),
        dict(
            employment_income=30_000,
            savings_interest_income=3_000,
            dividend_income=30_000,
        ),
        dict(dividend_income=45_000),
        dict(employment_income=150_000, dividend_income=9_000),
    ]
    people = {
        f"p{i}": {"age": {year: 40}, **{k: {year: v} for k, v in income.items()}}
        for i, income in enumerate(incomes)
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {f"b{i}": {"members": [p]} for i, p in enumerate(people)},
            "households": {
                f"h{i}": {"members": [p], "country": {year: "ENGLAND"}}
                for i, p in enumerate(people)
            },
        }
    )

    def value(name):
        return sim.calculate(name, year).astype(float)

    c = _context(
        sim.populations["person"],
        year,
        lambda period: sim.tax_benefit_system.parameters(str(period)),
    )
    savings = c.savings[:, 0] - value("received_allowances_savings_income")
    dividends = c.dividends[:, 0] - value("received_allowances_dividend_income")
    first = c.step_3_income[:, 0] - savings - dividends
    tax = step_5_tax(c, first[:, None], savings[:, None], dividends[:, None])[:, 0]
    np.testing.assert_allclose(tax, value("income_tax"), atol=0.05)
    # By hand. Taxed dividends are cash x 10/9 less any allowance; the credit
    # leaves 0%, 22.5% and 27.5%.
    taxed_dividends = value("taxable_dividend_income") - (
        value("received_allowances_dividend_income")
    )
    np.testing.assert_allclose(
        value("dividend_income_tax") - 0.1 * taxed_dividends,
        [
            (19_400 + 100_000 / 3 - 31_785) * 0.225,
            (22_400 + 100_000 / 3 - 31_785) * 0.225,
            (50_000 - 10_600 - 31_785) * 0.225,
            10_000 * 0.275,
        ],
        atol=0.05,
    )


def couples_2015(rows):
    """Married couples in England aged 40 in 2015-16, in which one spouse has
    the pay and dividends given and the other has no income."""
    year = 2015
    people, benunits, households = {}, {}, {}
    for i, amounts in enumerate(rows):
        members = [f"r{i}", f"p{i}"]
        people[f"r{i}"] = {
            "age": {year: 40},
            **{name: {year: amount} for name, amount in amounts.items()},
        }
        people[f"p{i}"] = {"age": {year: 40}}
        benunits[f"b{i}"] = {"members": members, "is_married": {year: True}}
        households[f"h{i}"] = {"members": members, "country": {year: "ENGLAND"}}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


# Pay, dividends and other amounts, whether the recipient qualifies for the
# Marriage Allowance, and income tax. The reduction is 20% of 1,060 = 212. Pay
# less the 10,600 allowance bears 20%, and the credit covers the 10% on dividends
# up to the 31,785 limit and leaves 22.5% of the rest.
AT_THE_2015_LIMIT = [
    # 27,346.32 x 10/9 = 30,384.80, so income is 42,385: at the limit.
    # 1,400.20 x 20% - 212 = 68.04.
    (dict(employment_income=12_000.20, dividend_income=27_346.32), True, 68.04),
    # The same with 24,644.97 x 10/9 = 27,383.30: 4,401.70 x 20% - 212 = 668.34.
    (dict(employment_income=15_001.70, dividend_income=24_644.97), True, 668.34),
    # A penny less pay, a penny more, and a penny more of dividends, which is
    # 1.1p with its credit.
    (dict(employment_income=12_000.19, dividend_income=27_346.32), True, 68.038),
    (dict(employment_income=12_000.21, dividend_income=27_346.32), False, 280.044),
    (dict(employment_income=12_000.20, dividend_income=27_346.33), False, 280.043),
    # 27,346.33 x 10/9 = 30,384.8111..., so with 12,000.18 of pay income is
    # 0.9p under the limit, and with 12,000.19 a ninth of a penny over it.
    (dict(employment_income=12_000.18, dividend_income=27_346.33), True, 68.036),
    (dict(employment_income=12_000.19, dividend_income=27_346.33), False, 280.038),
    # An 800 gift raises the limit by 1,000.
    (
        dict(employment_income=13_000.20, dividend_income=27_346.32, gift_aid=800),
        True,
        268.04,
    ),
    (
        dict(employment_income=13_000.21, dividend_income=27_346.32, gift_aid=800),
        False,
        480.044,
    ),
]


def test_income_at_the_2015_basic_rate_limit_keeps_the_marriage_allowance():
    """ITA 2007 s. 55B(2)(b): the recipient pays no rate above basic, and income
    up to the limit bears none (s. 10(2))."""
    sim = couples_2015([row[0] for row in AT_THE_2015_LIMIT])
    meets = sim.calculate("meets_marriage_allowance_income_conditions", 2015)[0::2]
    assert meets.tolist() == [row[1] for row in AT_THE_2015_LIMIT]
    tax = sim.calculate("income_tax", 2015).astype(float)[0::2]
    np.testing.assert_allclose(tax, [row[2] for row in AT_THE_2015_LIMIT], atol=0.006)


# Pay, dividends and the Personal Allowance: 10,600 less a pound for each whole
# 2 pounds of income over 100,000.
ON_THE_2015_TAPER = [
    # 63,001.80 x 10/9 = 70,002, so income is 100,001.99.
    (29_999.99, 63_001.80, 10_600),
    (30_000.00, 63_001.80, 10_599),
    (30_000.01, 63_001.80, 10_599),
    # 54,001.62 x 10/9 = 60,001.80, so income is 100,001.99 again.
    (40_000.19, 54_001.62, 10_600),
    (40_000.20, 54_001.62, 10_599),
    # 54,001.63 x 10/9 = 60,001.8111...: income a ninth of a penny over the step,
    # and 54,001.61 x 10/9 = 60,001.7888...: a ninth of a penny under it.
    (40_000.19, 54_001.63, 10_599),
    (40_000.21, 54_001.61, 10_600),
]


def test_income_below_a_2015_taper_step_keeps_the_allowance():
    """ITA 2007 s. 35(2) and (3): half the excess comes off, and what is left is
    rounded up to a whole pound."""
    sim = couples_2015(
        [
            dict(employment_income=pay, dividend_income=dividends)
            for pay, dividends, _ in ON_THE_2015_TAPER
        ]
    )
    allowance = sim.calculate("personal_allowance", 2015)[0::2]
    assert allowance.tolist() == [row[2] for row in ON_THE_2015_TAPER]
    # The first row: 29,999.99 of pay takes the whole allowance. 19,399.99 x 20%
    # + (89,401.99 - 31,785) x 22.5% = 16,843.82.
    tax = sim.calculate("income_tax", 2015).astype(float)
    assert tax[0] == pytest.approx(16_843.82, abs=0.01)


def test_child_benefit_charge_reads_the_income_entered_in_2015():
    """ITEPA 2003 s. 681C(2) and (3)(b): one percentage point for each whole 100
    of income over 50,000. 9,000.01 x 10/9 = 10,000.0111... and 9,000 x 10/9 =
    10,000. The last two are a ninth of a penny either side of a step."""
    rows = [
        (40_099.99, 9_000.00, 0),
        (40_100.00, 9_000.00, 11),
        (40_099.99, 9_000.01, 11),
        (40_100.01, 8_999.99, 0),
    ]
    year = 2015
    people, benunits, households = {}, {}, {}
    for i, (pay, dividends, _) in enumerate(rows):
        members = [f"r{i}", f"c{i}"]
        people[f"r{i}"] = {
            "age": {year: 40},
            "employment_income": {year: pay},
            "dividend_income": {year: dividends},
        }
        people[f"c{i}"] = {"age": {year: 5}}
        benunits[f"b{i}"] = {"members": members, "child_benefit": {year: 1_100}}
        households[f"h{i}"] = {"members": members, "country": {year: "ENGLAND"}}
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    charge = sim.calculate("CB_HITC", year)[0::2]
    assert charge.tolist() == [row[2] for row in rows]


@pytest.mark.parametrize(
    "year,rates,thresholds,dividend_allowance",
    [
        (2016, [0.075, 0.325, 0.381, 0.381], [0, 32_000, 150_000, 10_000_000], 5_000),
        (2026, [0.1075, 0.3575, 0.3935, 0.3935], [0, 37_700, 125_140, 10_000_000], 500),
    ],
)
def test_modern_dividend_parameters_remain_unchanged(
    system, year, rates, thresholds, dividend_allowance
):
    income_tax = system.parameters(f"{year}-01-01").gov.hmrc.income_tax
    assert income_tax.rates.dividends.rates == rates
    assert income_tax.rates.dividends.thresholds == thresholds
    assert income_tax.allowances.dividend_allowance == dividend_allowance
