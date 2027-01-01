"""ITA 2007 ss. 10, 12A and 12B, and FA 2016 s. 6."""

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def savings_case(year, band, rate, cases):
    people = {}
    households = {}
    units = {}
    expected = []
    for country in ("ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        for rows in (cases, cases[::-1]):
            members = []
            for pay, interest, tax in rows:
                name = f"person{len(people)}"
                members.append(name)
                people[name] = {
                    "age": {year: 45},
                    "employment_income": {year: pay},
                    "savings_interest_income": {year: interest},
                    "personal_pension_contributions": {year: 0},
                    "dividend_income": {year: 0},
                }
                units[f"unit{name}"] = {"members": [name]}
                # Scotland also sets its own pay rates from 2017-18.
                if year == 2017 and country == "SCOTLAND":
                    tax -= 200
                expected.append(tax)
            households[f"home{len(households)}"] = {
                "members": members,
                "country": {year: country},
            }
    simulation = Simulation(
        situation=dict(people=people, households=households, benunits=units),
        reform={
            f"gov.hmrc.income_tax.rates.uk[{band}].rate": {
                f"{year}-01-01.{year}-12-31": rate
            }
        },
    )
    np.testing.assert_allclose(
        simulation.calculate("income_tax", year), expected, atol=0.01, rtol=0
    )


def test_basic_rate_reform_in_2016():
    # £10,000 of pay plus interest above the £1,000 nil band.
    savings_case(2016, 0, 0.22, [(21_000, 2_000, 2_420), (21_000, 0, 2_200)])


@pytest.mark.parametrize("penny", [-0.01, 0, 0.01])
def test_savings_allowances(penny):
    # Test both nil bands with interest just below, at and above the limit.
    excess = max(0, penny)
    savings_case(
        2016,
        1,
        0.41,
        [
            (21_000, 1_000 + penny, 2_000 + excess * 0.20),
            (44_000, 500 + penny, 6_810 + excess * 0.41),
        ],
    )


def test_higher_rate_reform_in_2016():
    # £32,000 at 20%, then £1,000 of pay and £9,000 of interest at 41%.
    savings_case(2016, 1, 0.41, [(44_000, 9_500, 10_500), (44_000, 0, 6_810)])


def test_additional_rate_reform_in_2016():
    # £6,400 + £118,000 at 40%, then all income over £150,000 at 46%.
    savings_case(2016, 2, 0.46, [(160_000, 2_000, 59_120), (160_000, 0, 58_200)])


def test_before_savings_allowance():
    # £10,400 of pay and all £2,000 of interest at 22%. The second saver
    # uses the £5,000 starting band before paying 22% on the last £1,000.
    savings_case(2015, 0, 0.22, [(21_000, 2_000, 2_728), (10_600, 6_000, 220)])


@pytest.mark.parametrize("uk_too,tax", [(False, 4_780), (True, 4_988)])
def test_a_reform_of_the_savings_rates_stands(uk_too, tax):
    # £10,400 of pay at 20% or 22%, and £15,000 of interest at 18%.
    rates = "gov.hmrc.income_tax.rates."
    reform = {
        rates + "savings.basic": 0.18,
        rates + "savings.higher": 0.38,
        rates + "savings.additional": 0.43,
    }
    if uk_too:
        reform |= {
            rates + "uk[0].rate": 0.22,
            rates + "uk[1].rate": 0.41,
            rates + "uk[2].rate": 0.46,
        }
    simulation = Simulation(
        situation={
            "people": {
                "saver": {
                    "age": {2015: 45},
                    "employment_income": {2015: 21_000},
                    "savings_interest_income": {2015: 15_000},
                }
            }
        },
        reform={path: {"2015-01-01.2015-12-31": rate} for path, rate in reform.items()},
    )
    assert simulation.calculate("income_tax", 2015)[0] == pytest.approx(tax, abs=0.01)


@pytest.mark.parametrize(
    "threshold,rate,tax",
    [
        # £31,785 at 20%, £68,215 at 40%, £50,000 at 43% and £25,000 at 45%.
        (100_000, 0.43, 66_393),
        # £20,000 at 20%, £11,785 at 30%, £118,215 at 40% and £25,000 at 45%.
        (20_000, 0.30, 66_071.50),
        # £31,785 at 20%, £118,215 at 40% and £25,000 at 45%.
        (180_000, 0.55, 64_893),
    ],
)
def test_a_reform_of_the_extra_bracket_keeps_the_savings_rates(threshold, rate, tax):
    # £160,000 of pay and £15,000 of interest, all of it above £150,000.
    bracket = "gov.hmrc.income_tax.rates.uk[3]."
    year = "2015-01-01.2015-12-31"
    simulation = Simulation(
        situation={
            "people": {
                "saver": {
                    "age": {2015: 45},
                    "employment_income": {2015: 160_000},
                    "savings_interest_income": {2015: 15_000},
                }
            }
        },
        reform={
            bracket + "threshold": {year: threshold},
            bracket + "rate": {year: rate},
        },
    )
    assert simulation.calculate("income_tax", 2015)[0] == pytest.approx(tax, abs=0.01)


def test_separate_savings_rates_from_2017():
    # £10,000 at 22%, then £1,000 at the independent 20% savings rate.
    savings_case(2017, 0, 0.22, [(21_500, 2_000, 2_400), (21_500, 0, 2_200)])


@pytest.mark.parametrize("penny", [-0.01, 0, 0.01])
def test_savings_allowance_changes_at_uk_limits(penny):
    # £43,000 and £150,000 gross. Crossing each UK limit costs £500
    # of nil band at the rate below that limit (ITA 2007 s. 12B(8)).
    lower = 31_000 * 0.22
    upper = 32_000 * 0.22 + 117_500 * 0.40
    if penny > 0:
        lower += 500 * 0.22 + penny * 0.40
        upper += 500 * 0.40 + penny * 0.45
    else:
        lower += penny * 0.22
        upper += penny * 0.40
    savings_case(
        2016, 0, 0.22, [(41_000, 2_000 + penny, lower), (148_000, 2_000 + penny, upper)]
    )
