"""The basic rate, or the Scottish basic rate, in the notional tax on a trading
profit and in the Marriage Allowance reduction (uk_or_scottish_basic_rate).

A person's result must not depend on who else is in the simulation. The rate
must also be the Scottish basic rate whatever other Scottish bands exist.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

READERS = [
    "carers_allowance_earnings",
    "esa_exempt_work_earnings",
    "pension_credit_self_employment_deductions",
    "council_tax_reduction_scotland_self_employment_deductions",
    "council_tax_reduction_working_age_person_earned_income",
    "marriage_allowance_appropriate_percentage",
]
YEARS = range(2015, 2028)
# Profits in pence, so that float32 and float64 products differ.
PROFITS = [40_000.44, 17_345.67, 23_456.78, 31_234.56, 52_345.67, 98_765.43]
STARTER_RATE = "gov.hmrc.income_tax.rates.scotland.rates[0].rate"


def simulate(countries, profits=PROFITS):
    """One single adult for each country and profit, in that order."""
    people = [(country, profit) for country in countries for profit in profits]
    return Simulation(
        situation={
            "people": {
                f"person_{i}": {
                    "age": {year: 40 for year in YEARS},
                    "self_employment_income": {year: profit for year in YEARS},
                }
                for i, (_, profit) in enumerate(people)
            },
            "benunits": {
                f"benunit_{i}": {"members": [f"person_{i}"]} for i in range(len(people))
            },
            "households": {
                f"household_{i}": {
                    "members": [f"person_{i}"],
                    "country": {year: country for year in YEARS},
                }
                for i, (country, _) in enumerate(people)
            },
        }
    )


def test_other_peoples_country_does_not_change_the_notional_tax():
    countries = ["ENGLAND", "WALES", "NORTHERN_IRELAND", "SCOTLAND"]
    together = simulate(countries)
    size = len(PROFITS)
    for i, country in enumerate(countries):
        alone = simulate([country])
        for year in YEARS:
            for variable in READERS:
                np.testing.assert_array_equal(
                    alone.calculate(variable, year),
                    together.calculate(variable, year)[i * size : (i + 1) * size],
                    err_msg=f"{variable} in {country} in {year}",
                )


def test_an_english_trader_alone_pays_the_notional_tax_to_the_penny():
    # (40,000.44 - 12,570) x (20% tax + 6% Class 4) = 7,131.9144.
    alone = simulate(["ENGLAND"], [40_000.44])
    for variable in READERS[2:4]:
        assert f"{alone.calculate(variable, 2025)[0]:.2f}" == "7131.91"


def test_a_reform_without_the_starter_rate_leaves_the_scottish_basic_rate():
    # Without the starter band the Scottish scale in force lists the basic rate
    # first and the intermediate rate, 21%, second.
    sim = simulate(["SCOTLAND"], [20_000])
    before = {variable: sim.calculate(variable, 2025)[0] for variable in READERS}
    parameters = sim.tax_benefit_system.parameters
    parameters.get_child(STARTER_RATE).update(period="2025", value=None)
    sim.tax_benefit_system.reset_parameter_caches()
    sim.reset_calculations()
    scale = parameters("2025").gov.hmrc.income_tax.rates.scotland.rates
    assert scale.rates[:2] == [0.2, 0.21]
    for variable in READERS:
        assert sim.calculate(variable, 2025)[0] == before[variable], variable
