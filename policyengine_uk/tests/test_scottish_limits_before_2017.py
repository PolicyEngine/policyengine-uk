"""The limits a Scottish taxpayer's income meets before 2017-18.

Scotland set its first limit, £31,500, for 2017-18. In 2015-16 and 2016-17 the
UK limits applied: £31,785 and £32,000. FA 2004 s. 192(4) then raised them for
relief at source where some income would bear the higher rate, savings included.
https://www.legislation.gov.uk/ukpga/2007/3/section/11A/2016-04-06
https://www.legislation.gov.uk/ukpga/2004/12/section/192/2015-04-06
https://www.legislation.gov.uk/ukpga/2004/12/section/227/2016-04-06
"""

import numpy as np
import pytest
from test_payroll_report_with_other_income import (
    HOUSING_BENEFIT,
    INPUT,
    amount,
    council_tenant,
)

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

SCOTLAND_AND_ENGLAND = ("SCOTLAND", "ENGLAND")


def adults(year, countries=SCOTLAND_AND_ENGLAND, **inputs):
    """One adult of 45 with these incomes in each country."""
    names = [f"adult_{i}" for i in range(len(countries))]
    return Simulation(
        situation={
            "people": {
                name: {
                    "age": {year: 45},
                    **{key: {year: value} for key, value in inputs.items()},
                }
                for name in names
            },
            "benunits": {f"{name}_unit": {"members": [name]} for name in names},
            "households": {
                f"{name}_home": {"members": [name], "country": {year: country}}
                for name, country in zip(names, countries)
            },
        }
    )


@pytest.mark.parametrize(
    "year, pay, charge",
    [
        # £20,000 of the £60,000 is above the £40,000 annual allowance.
        # 2016-17: £11,000 allowance and £32,000 limit. Up to the limit the
        # contribution raises nothing. £500 of the limit is left at £42,500:
        # £500 x 20% + £19,500 x 40%.
        (2016, 42_499.99, [7_900, 7_900]),
        (2016, 42_500.00, [7_900, 7_900]),
        (2016, 42_500.01, [7_900, 7_900]),
        (2016, 42_999.99, [8_000, 8_000]),
        (2016, 43_000.00, [8_000, 8_000]),
        # A penny is taxed at 40%, so the limit rises to £52,000.
        (2016, 43_000.01, [4_000, 4_000]),
        # 2015-16: £10,600 and £31,785. £285 of the limit is left at £42,100:
        # £285 x 20% + £19,715 x 40%.
        (2015, 42_099.99, [7_943, 7_943]),
        (2015, 42_100.00, [7_943, 7_943]),
        (2015, 42_100.01, [7_943, 7_943]),
        (2015, 42_384.99, [8_000, 8_000]),
        (2015, 42_385.00, [8_000, 8_000]),
        (2015, 42_385.01, [4_000, 4_000]),
        # 2017-18: £11,500 and Scotland's own £31,500. England has £33,500:
        # £2,000 x 20% + £18,000 x 40%.
        (2017, 42_999.99, [8_000, 7_600]),
        (2017, 43_000.00, [8_000, 7_600]),
        (2017, 43_000.01, [4_000, 7_600]),
    ],
)
def test_the_pension_charge_a_penny_each_side_of_the_limits(year, pay, charge):
    sim = adults(
        year,
        employment_income=pay,
        personal_pension_contributions=20_000,
        employer_pension_contributions=40_000,
        # Finance Act 2004 s. 228C splits 2015-16 at 9 July.
        **({"pension_input_share_before_9_july_2015": 0} if year == 2015 else {}),
    )
    np.testing.assert_allclose(
        sim.calculate("personal_pension_contributions_tax", year), charge, atol=0.02
    )


def test_a_couple_elects_the_lower_total_when_the_limits_move():
    # 2016-17, one home in Scotland. The first spouse pays the UK rates on
    # £21,000: £2,000, or £1,780 with the Marriage Allowance of £220 (ITA 2007
    # ss. 55B and 55C). The second has £42,500 of pay, £15,000 of interest and a
    # pension charge. Without the election they pay £2,000 + £12,000, with it
    # £1,780 + £12,440, so they don't elect.
    year = 2016
    sim = Simulation(
        situation={
            "people": {
                "uk_rates": {
                    "age": {year: 45},
                    "pays_scottish_income_tax": {year: False},
                    "employment_income": {year: 21_000},
                },
                "scottish_rates": {
                    "age": {year: 38},
                    "pays_scottish_income_tax": {year: True},
                    "employment_income": {year: 42_500},
                    "savings_interest_income": {year: 15_000},
                    "personal_pension_contributions": {year: 20_000},
                    "employer_pension_contributions": {year: 40_000},
                },
            },
            "benunits": {"couple": {"members": ["uk_rates", "scottish_rates"]}},
            "households": {
                "home": {
                    "members": ["uk_rates", "scottish_rates"],
                    "country": {year: "SCOTLAND"},
                }
            },
        }
    )
    np.testing.assert_allclose(
        sim.calculate("income_tax", year), [2_000, 12_000], atol=0.02
    )


@pytest.mark.parametrize("region", ["SCOTLAND", "LONDON"])
@pytest.mark.parametrize(
    "year, inputs, tax",
    [
        # £39,000 of the pay, pension and interest is taxable. Some of it bears
        # 40%, so the £5,000 contribution raises the £32,000 limit to £37,000.
        # The least tax (ITA 2007 s. 25(2)) sets £8,000 of the allowance
        # against interest: £37,000 x 20%, £500 at nil and £1,500 x 40%.
        (
            2016,
            {
                "private_pension_income": 20_000,
                "savings_interest_income": 10_000,
                "personal_pension_contributions": 5_000,
            },
            8_000,
        ),
        # 2015-16 had no savings allowance. £29,400 x 20%, £7,385 x 20% up to
        # £36,785 and £2,615 x 40%.
        (
            2015,
            {
                "private_pension_income": 20_000,
                "savings_interest_income": 10_000,
                "personal_pension_contributions": 5_000,
            },
            8_403,
        ),
        # £32,000.01 of the pay and pension is taxable. The penny over the limit
        # bears 40%, so the limit rises to £40,000. The least tax
        # (ITA 2007 s. 25(2)) sets £8,000 of the allowance against dividends:
        # £40,000 x 20%, £5,000 at nil and £7,000 x 32.5%.
        (
            2016,
            {
                "private_pension_income": 23_000.01,
                "dividend_income": 20_000,
                "personal_pension_contributions": 8_000,
            },
            10_275,
        ),
    ],
    ids=["interest_2016", "interest_2015", "a_penny_over"],
)
def test_housing_benefit_raises_the_uk_limits_for_a_scottish_claimant(
    region, year, inputs, tax
):
    # A pensioner with £20,000 of pay, £1,800 or more of tax taken from it, and
    # investments that the council counts. No National Insurance is due at 70.
    # Income less the tax, half the contribution and the £260 disregard.
    pay = 20_000
    allowance = {2015: 10_600, 2016: 11_000}[year]
    invested = inputs.get("savings_interest_income", 0) + inputs.get(
        "dividend_income", 0
    )
    sim = council_tenant(
        region=region,
        year=year,
        benunit={"would_claim_pc": False},
        age=70,
        employment_income=pay,
        part_2_capital_income=invested,
        part_2_capital_value=12_000,
        **inputs,
        **{INPUT: 0.2 * (pay - allowance)},
    )
    income = pay + inputs["private_pension_income"] + invested
    expected = income - tax - inputs["personal_pension_contributions"] / 2 - 260
    assert amount(sim, HOUSING_BENEFIT, year) == pytest.approx(expected, abs=0.04)


@pytest.mark.parametrize(
    "changes, tax",
    [
        # Pay of £15,000 and £3,000 of interest, with £2,000 paid into a
        # personal pension. £4,000 of the pay is taxable and leaves £1,000 of
        # the £5,000 starting band. With the £1,000 savings allowance £1,000 of
        # interest is taxed: £200. The provider claims £400 of the relief.
        ({}, [800 - 400 + 200] * 2),
        # ITA 2007 s. 6A works the Scottish rate out from the UK one. A UK
        # basic rate of 22% gives £880 on the pay and £440 of relief.
        # Under ITA 2007 ss. 10 and 11A the £1,000 of taxable interest
        # also bears the UK basic rate in both countries: £1,000 × 22% = £220.
        ({"uk[0].rate": 0.22}, [880 - 440 + 220] * 2),
        # A Scottish basic rate of 19% gives £760 on the pay. The law would take
        # back £20 of the relief given at 20% (FA 2004 s. 192B, #3849).
        ({"scotland.rates[1].rate": 0.19}, [760 - 400 + 200, 800 - 400 + 200]),
    ],
    ids=["current_law", "uk_basic_rate", "scottish_basic_rate"],
)
def test_the_starting_rate_band_follows_the_scottish_rate_of_2016(changes, tax):
    sim = adults(
        2016,
        employment_income=15_000,
        savings_interest_income=3_000,
        personal_pension_contributions=2_000,
    )
    parameters = sim.tax_benefit_system.parameters
    for path, value in changes.items():
        parameters.get_child(f"gov.hmrc.income_tax.rates.{path}").update(
            period="2016", value=value
        )
    sim.tax_benefit_system.reset_parameter_caches()
    sim.reset_calculations()
    np.testing.assert_allclose(sim.calculate("income_tax", 2016), tax, atol=0.02)
