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
    np.testing.assert_allclose(tax, value("income_tax_pre_charges"), atol=0.05)
    # By hand. Taxed dividends are cash x 10/9 less any allowance; the credit
    # leaves 0%, 22.5% and 27.5%.
    np.testing.assert_allclose(
        value("dividend_income_tax"),
        [
            (19_400 + 100_000 / 3 - 31_785) * 0.225,
            (22_400 + 100_000 / 3 - 31_785) * 0.225,
            (50_000 - 10_600 - 31_785) * 0.225,
            10_000 * 0.275,
        ],
        atol=0.05,
    )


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
