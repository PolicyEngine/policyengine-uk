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

from fractions import Fraction
from math import ceil, floor
from pathlib import Path

import numpy as np
import pytest
import yaml
from policyengine_core.parameters import Parameter
from policyengine_core.periods import period

import policyengine_uk
from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.utils.income_tax_allocation import (
    _context,
    _only_entry,
    adjusted_net_income_for_thresholds,
    step_5_tax,
)
from policyengine_uk.utils.scenario import Scenario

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
    the amounts given and the other has no income."""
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
    # Four entries, none of them small: 14,850.27 x 10/9 = 16,500.30, and
    # 65,536.09 + 16,500.30 - 39,651.39 of pension relief = 42,385. Tax is
    # 15,284.70 x 20% - 212. Then a penny less pay and a penny more.
    (
        dict(
            employment_income=65_536.09,
            employee_pension_contributions=39_651.39,
            dividend_income=14_850.27,
        ),
        True,
        2_844.94,
    ),
    (
        dict(
            employment_income=65_536.08,
            employee_pension_contributions=39_651.39,
            dividend_income=14_850.27,
        ),
        True,
        2_844.938,
    ),
    (
        dict(
            employment_income=65_536.10,
            employee_pension_contributions=39_651.39,
            dividend_income=14_850.27,
        ),
        False,
        3_056.944,
    ),
    # Rent less finance costs, all deductible in 2015-16, in place of pay:
    # 20,000.50 - 8,000.30 = 12,000.20. Then 12,000.19 with a penny more of
    # dividends, a ninth of a penny over the limit as above.
    (
        dict(
            property_income=20_000.50,
            property_finance_costs=8_000.30,
            dividend_income=27_346.32,
        ),
        True,
        68.04,
    ),
    (
        dict(
            property_income=20_000.49,
            property_finance_costs=8_000.30,
            dividend_income=27_346.33,
        ),
        False,
        280.038,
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
    # The tax band reads the same income.
    band = np.asarray(sim.calculate("tax_band", 2015), dtype=str)[0::2]
    assert list(band) == ["BASIC" if row[1] else "HIGHER" for row in AT_THE_2015_LIMIT]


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
    # Income 100,001.9944... and 100,001.9933..., which float32 holds as 100,002.
    # A penny more pay takes the first over the step.
    (32_223.95, 61_000.24, 10_600),
    (32_222.66, 61_001.40, 10_600),
    (32_223.96, 61_000.24, 10_599),
    # 90,001.91 + 9,000.08 × 10/9 is a ninth of a penny below £100,002.
    (90_001.91, 9_000.08, 10_600),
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


def families_2015(rows, scenario=None):
    """Couples in 2015-16 with a child and 1,100 of Child Benefit. Each row is
    the two spouses' amounts and the country."""
    year = 2015
    people, benunits, households = {}, {}, {}
    for i, (*spouses, country) in enumerate(rows):
        members = [f"a{i}", f"b{i}", f"c{i}"]
        for name, amounts in zip(members, [*spouses, dict(age=5)]):
            people[name] = {key: {year: value} for key, value in amounts.items()}
        benunits[f"u{i}"] = {
            "members": members,
            "is_married": {year: True},
            "child_benefit": {year: 1_100},
        }
        households[f"h{i}"] = {"members": members, "country": {year: country}}
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, scenario=scenario)


def test_tied_payer_has_income_below_the_first_step():
    """Main selects the older adult on a stored tie. Their exact income
    £40,100.01 + £8,999.99 x 10/9 falls just short of £50,100."""
    lower = dict(age=45, employment_income=40_100.01, dividend_income=8_999.99)
    higher = dict(age=40, employment_income=50_100)
    sim = families_2015([(lower, higher, "ENGLAND"), (higher, lower, "ENGLAND")])
    assert sim.calculate("CB_HITC", 2015).tolist() == [0, 0, 0, 0, 0, 0]


def test_the_partner_who_gets_child_benefit_is_charged_at_equal_2015_incomes():
    """£41,100 of pay and £9,000 of dividends, with the credit of £1,000, are the
    partner's £51,100 of pay to the penny. Neither income exceeds the other, so
    the charge falls on the partner entitled to the benefit (ITEPA 2003
    s. 681B). Main ranks whole pence. A ninth of a penny leaves a tie,
    but a full penny more in dividends changes the payer."""
    paid = dict(age=45, employment_income=51_100)
    rows, expected = [], []
    for pay, dividends, claims, charged in [
        (41_100, 9_000, True, "dividends"),
        (41_100, 9_000, False, "paid"),
        (41_100, 9_000.01, False, "dividends"),
        (41_099.99, 9_000.01, False, "paid"),
        (41_100.01, 8_999.99, True, "dividends"),
    ]:
        mixed = dict(age=40, employment_income=pay, dividend_income=dividends)
        partner = dict(paid)
        (mixed if claims else partner)["child_benefit_reported"] = 1_076
        for couple in ([mixed, partner], [partner, mixed]):
            rows.append((*couple, "ENGLAND"))
            expected += [(one is mixed) == (charged == "dividends") for one in couple]
    sim = families_2015(rows)
    adults = np.arange(3 * len(rows)) % 3 < 2
    assert sim.calculate("is_higher_earner", 2015)[adults].tolist() == expected
    charge = sim.calculate("CB_HITC", 2015)[adults]
    np.testing.assert_array_equal(charge, np.where(expected, [121] * 16 + [110] * 4, 0))


def test_child_benefit_opt_out_reads_the_income_entered_in_2015():
    """A family that opted out takes payment again once the charge would be less
    than the whole benefit, below 60,000. Income is 50,000.01 + 9,999.9888... =
    59,999.9988..., then 60,000."""
    year = 2015
    rows = [(50_000.01, 8_999.99, 1_100), (50_000.00, 9_000.00, 0)]
    people, benunits, households = {}, {}, {}
    for i, (pay, dividends, _) in enumerate(rows):
        members = [f"r{i}", f"c{i}"]
        people[f"r{i}"] = {
            "age": {year: 40},
            "employment_income": {year: pay},
            "dividend_income": {year: dividends},
        }
        people[f"c{i}"] = {"age": {year: 5}}
        benunits[f"b{i}"] = {
            "members": members,
            "would_claim_child_benefit": {year: True},
            "child_benefit_opts_out": {year: True},
            "child_benefit_entitlement": {year: 1_100},
        }
        households[f"h{i}"] = {"members": members, "country": {year: "ENGLAND"}}
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    assert sim.calculate("child_benefit", year).tolist() == [row[2] for row in rows]


def test_household_child_benefit_charge_adds_the_incomes_entered_in_2015():
    """The reform that charges on the couple's income together reads the same
    incomes: 41,099.9988... + 9,000 is below the first step, and 41,099.9888... +
    9,000.0111... = 50,100 is on it."""
    rows = [
        (
            dict(age=45, employment_income=31_100.01, dividend_income=8_999.99),
            dict(age=40, employment_income=9_000),
            "ENGLAND",
        ),
        (
            dict(age=45, employment_income=31_100, dividend_income=8_999.99),
            dict(age=40, employment_income=9_000, dividend_income=0.01),
            "ENGLAND",
        ),
    ]
    scenario = Scenario(
        applied_before_data_load=True,
        parameter_changes={
            "gov.contrib.conservatives.cb_hitc_household": {"year:2015:15": True}
        },
    )
    charge = families_2015(rows, scenario).calculate("CB_HITC", 2015)
    assert charge.tolist() == [0, 0, 0, 11, 0, 0]

    # The reform combines the two partners only. Even £60,000 of gross
    # dividends belonging to each child leaves both charges unchanged.
    sim = families_2015(rows, scenario)
    sim.set_input(
        "dividend_income", 2015, [8_999.99, 0, 54_000, 8_999.99, 0.01, 54_000]
    )
    assert sim.calculate("CB_HITC", 2015).tolist() == [0, 0, 0, 11, 0, 0]


def test_an_entry_is_recovered_only_where_one_whole_pence_amount_fits():
    rng = np.random.default_rng(1)
    # Every whole-pence amount under 131,072, and whole pounds up to 262,144.
    pence = np.concatenate(
        [
            rng.integers(-13_107_200, 13_107_200, 100_000),
            100 * rng.integers(131_072, 262_144, 10_000),
        ]
    )
    held = (pence / 100).astype(np.float32).astype(np.float64)
    np.testing.assert_array_equal(_only_entry(held), pence / 100)
    # Two amounts that store as one, amounts not in whole pence, and no amount.
    others = np.array([190_529.98, 190_529.99, 0.125, 10_000 / 3, 1e6, np.inf, np.nan])
    assert np.isnan(_only_entry(others.astype(np.float32).astype(np.float64))).all()


def draw_spouse(rng, target):
    """Amounts in pence whose income falls within two pence of ``target``."""
    while True:
        share = rng.dirichlet([1, 1, 1])
        dividends = int(share[0] * target * 90) if rng.random() < 0.9 else 0
        savings = int(share[1] * target * 100) if rng.random() < 0.4 else 0
        gift = int(rng.integers(0, 800_000)) if rng.random() < 0.3 else 0
        loss = int(rng.integers(0, 1_000_000)) if rng.random() < 0.2 else 0
        relief = int(rng.integers(0, 4_500_000)) if rng.random() < 0.5 else 0
        other = Fraction(10 * dividends, 9) + savings - loss - Fraction(5 * gift, 4)
        nudge = int(rng.integers(-1, 3))
        if rng.random() < 0.3:
            # Pay in whole pounds, often above 131,072, and the pension
            # contributions bring income to the target.
            pay = 100 * int(rng.integers(20_000, 200_000))
            relief = floor(pay + other - 100 * target) + nudge
        else:
            pay = floor(100 * target - other + relief) + nudge
        entries = [pay, dividends, savings, gift, loss, relief]
        if not 0 <= relief <= pay - loss or min(entries) < 0:
            continue
        held = np.array(entries, dtype=np.float64) / 100
        if np.isfinite(_only_entry(held.astype(np.float32).astype(float))).all():
            return entries


def test_2015_limits_match_exact_fractions_whoever_is_listed_first():
    """Couples whose incomes fall on each limit, or a penny or less either side,
    against the law worked out in exact fractions. Half the couples have two
    incomes about the same, so that the higher one turns on a fraction of a
    penny."""
    rng = np.random.default_rng(2865)
    names = [
        "employment_income",
        "dividend_income",
        "savings_interest_income",
        "gift_aid",
        "trading_loss",
        "employee_pension_contributions",
    ]
    draws = {
        "nothing taxed": lambda: 10_600,
        "basic rate limit": lambda: 42_385,
        "charge": lambda: 50_000 + 100 * int(rng.integers(1, 101)),
        "taper": lambda: 100_000 + 2 * int(rng.integers(1, 10_601)),
        "higher rate limit": lambda: 150_000,
    }
    rows, expected = [], []
    for i in range(400):
        targets = [draws[kind]() for kind in rng.choice(list(draws), 2)]
        if rng.random() < 0.5:
            targets[1] = targets[0]
        country = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"][i % 4]
        spouses, answers, incomes = [], [], []
        for age, target in zip((45, 40), targets):
            entries = draw_spouse(rng, target)
            pay, dividends, savings, gift, loss, relief = entries
            taxed = pay + Fraction(10 * dividends, 9) + savings - loss - relief
            gross_gift = Fraction(5 * gift, 4)
            income = (taxed - gross_gift) / 100
            taper = max(0, income - 100_000) / 2
            allowance = max(0, ceil(10_600 - taper))
            above = taxed / 100 - allowance
            within = above - gross_gift / 100
            band = "NONE" if above <= 0 else "BASIC"
            if above > 0 and within > 31_785:
                band = "HIGHER" if within <= 150_000 else "ADDITIONAL"
            spouses.append(
                dict(
                    age=age,
                    makes_marriage_allowance_election=False,
                    **{name: entry / 100 for name, entry in zip(names, entries)},
                )
            )
            answers.append([allowance, within <= 31_785, band])
            incomes.append(income)
        # Compute the statutory steps for each possible payer independently.
        for income, answer in zip(incomes, answers):
            answer.append(11 * min(100, floor(max(0, income - 50_000) / 100)))
        for order in ((0, 1), (1, 0)):
            rows.append((*(spouses[spouse] for spouse in order), country))
            expected += [answers[spouse].copy() for spouse in order]
    sim = families_2015(rows)
    adults = np.arange(3 * len(rows)) % 3 < 2
    # Main ranks the stored incomes in whole pence, then prefers age 45.
    held = np.asarray(sim.calculate("adjusted_net_income", 2015), dtype=float)
    pence = np.rint(held[adults].reshape(-1, 2) * 100)
    for i, (left, right) in enumerate(pence):
        first = left > right or (left == right and rows[i][0]["age"] == 45)
        for j, pays in enumerate((first, not first)):
            answer = expected[2 * i + j]
            charge = answer.pop()
            answer.extend([pays, charge if pays else 0])
    for column, variable in enumerate(
        [
            "personal_allowance",
            "meets_marriage_allowance_income_conditions",
            "tax_band",
            "is_higher_earner",
            "CB_HITC",
        ]
    ):
        actual = sim.calculate(variable, 2015)
        if variable == "tax_band":
            actual = np.asarray(actual, dtype=str)
        wrong = [
            (rows[i // 2], i % 2, value, answer[column])
            for i, (value, answer) in enumerate(zip(actual[adults], expected))
            if value != answer[column]
        ]
        assert not wrong, (variable, len(wrong), wrong[:3])


def test_large_amounts_that_offset_keep_the_income_entered():
    """The sums pass through amounts far larger than the income they leave, and
    their rounding is no sign of another formula. Exact incomes are £50,100.0011
    (one step of the charge, 1% of £1,100) and £50,099.9944 (none)."""
    names = (
        "employment_income",
        "employment_expenses",
        "property_income",
        "property_finance_costs",
        "dividend_income",
        "trading_loss",
    )
    amounts = [
        (120_974.65, 90_009.77, 110_087.55, 100_131.09, 36_150.22, 30_988.25),
        (120_788.77, 90_128.19, 110_840.56, 100_109.98, 35_005.72, 30_186.41),
    ]
    partner = dict(age=45)
    rows = [
        (dict(age=40, **dict(zip(names, entries))), partner, "ENGLAND")
        for entries in amounts
    ]
    charge = np.asarray(families_2015(rows).calculate("CB_HITC", 2015))
    assert charge.tolist() == [11, 0, 0, 0, 0, 0]


def test_older_partner_pays_on_a_stored_tie():
    """£50,100.125 is both the stored income and the one worked out. The partner
    has £40,100.09 + £9,000.03 x 10/9 = £50,100.1233, stored as £50,100.125 too.
    Main selects the older partner for the £11, whoever is listed first."""
    first = dict(age=40, employment_income=50_100.25, gift_aid=0.10)
    second = dict(age=45, employment_income=40_100.09, dividend_income=9_000.03)
    rows = [(first, second, "ENGLAND"), (second, first, "ENGLAND")]
    sim = families_2015(rows)
    assert np.asarray(sim.calculate("CB_HITC", 2015)).tolist() == [0, 11, 0, 11, 0, 0]
    payers = np.asarray(sim.calculate("is_higher_earner", 2015)).tolist()
    assert payers == [False, True, False, True, False, False]


@pytest.mark.parametrize("year", [2016, 2020, 2026])
def test_later_years_use_the_income_the_model_holds(year):
    """There is no credit from 2016-17, so nothing is worked out again."""
    sim = Simulation(
        situation={
            "people": {
                "p": {
                    "employment_income": {year: 32_223.95},
                    "dividend_income": {year: 67_778.04},
                }
            }
        }
    )
    income = adjusted_net_income_for_thresholds(
        sim.populations["person"],
        period(year),
        sim.tax_benefit_system.parameters(f"{year}-01-01").gov.hmrc.income_tax,
    )
    held = sim.calculate("adjusted_net_income", year)
    assert income.dtype == np.float32
    np.testing.assert_array_equal(income, held)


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


def test_2015_limits_at_and_one_penny_either_side():
    # £9,000 cash adds exactly £10,000 including the credit. Use £90,000
    # at the higher limit so that the pay still distinguishes every penny.
    rows = []
    for limit in (42_385, 150_000, 100_000, 50_000, 60_000):
        gross = 100_000 if limit == 150_000 else 10_000
        for penny in (-0.01, 0, 0.01):
            adult = dict(
                age=40,
                employment_income=limit - gross + penny,
                dividend_income=gross * 0.9,
                makes_marriage_allowance_election=False,
            )
            rows.append((adult, dict(age=38), "ENGLAND"))
    sim = families_2015(rows)
    bands = np.asarray(sim.calculate("tax_band", 2015), dtype=str)[::3]
    assert list(bands[:6]) == [
        "BASIC",
        "BASIC",
        "HIGHER",
        "HIGHER",
        "HIGHER",
        "ADDITIONAL",
    ]
    # Section 35 rounds up the allowance after half of the excess comes off.
    allowance = sim.calculate("personal_allowance", 2015)[::3]
    assert allowance[6:9].tolist() == pytest.approx([10_600] * 3, abs=0.01)
    # Section 681C takes one point per complete £100, on £1,100.
    charge = sim.calculate("CB_HITC", 2015)[::3]
    assert charge[9:].tolist() == pytest.approx(
        [0, 0, 0, 1_089, 1_100, 1_100], abs=0.01
    )


def test_older_pensioner_at_the_2015_income_limit():
    pensions = [20_000, 27_699.99, 27_700, 27_700.01, 27_760]
    sim = couples_2015(
        [
            dict(
                age=80,
                private_pension_income=pension,
                state_pension=0,
                makes_marriage_allowance_election=False,
            )
            for pension in pensions
        ]
    )
    # Section 37 takes half the excess over £27,700 without rounding up.
    allowance = sim.calculate("personal_allowance", 2015)[::2]
    assert allowance.tolist() == pytest.approx(
        [10_660, 10_660, 10_660, 10_659.995, 10_630], abs=0.01
    )
    # (£20,000 - £10,660) x 20%.
    assert sim.calculate("income_tax", 2015)[0] == pytest.approx(1_868, abs=0.01)


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
@pytest.mark.parametrize(
    "claimant_pay, payer, charge",
    [
        # £40,100.01 and £8,999.99 x 10/9 are a ninth of a penny under £50,100.
        (40_100.01, "partner", 10),
        # The credit now takes the claimant past the partner.
        (40_100.02, "claimant", 10),
    ],
)
def test_a_ninth_of_a_penny_decides_who_owes_the_child_benefit_charge(
    claimant_pay, payer, charge, order
):
    adults = [
        (
            "claimant",
            {
                "age": 45,
                "employment_income": claimant_pay,
                "dividend_income": 8_999.99,
                "child_benefit_reported": 1_076.40,
            },
        ),
        ("partner", {"age": 40, "employment_income": 50_100}),
    ]
    people = {name: values for name, values in (adults[i] for i in order)}
    people["child"] = {"age": 6}
    members = list(people)
    sim = Simulation(
        situation={
            "people": {
                name: {key: {2015: value} for key, value in values.items()}
                for name, values in people.items()
            },
            "benunits": {"family": {"members": members, "is_married": {2015: True}}},
            "households": {"home": {"members": members}},
        }
    )
    charges = dict(zip(members, sim.calculate("CB_HITC", 2015)))
    assert charges[payer] == pytest.approx(charge, abs=0.01)
    assert sum(charges.values()) == pytest.approx(charge, abs=0.01)


@pytest.mark.parametrize(
    "year, taxable",
    [(1999, 9_000), (2000, 10_000), (2004, 10_000), (2005, 10_000), (2014, 10_000)],
)
def test_the_dividend_credit_from_april_1999(year, taxable):
    """Finance (No. 2) Act 1997 s. 30. Years before 2015 read the rules at 1
    January, so 1999 has none."""
    sim = Simulation(
        situation={"people": {"person": {"dividend_income": {year: 9_000}}}}
    )
    assert sim.calculate("taxable_dividend_income", year)[0] == pytest.approx(taxable)
