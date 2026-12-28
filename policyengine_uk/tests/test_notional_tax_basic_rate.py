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
RATES = "gov.hmrc.income_tax.rates"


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


def reform(sim, year, changes):
    """Set these Income Tax rate parameters for one year."""
    parameters = sim.tax_benefit_system.parameters
    for path, value in changes.items():
        parameters.get_child(f"{RATES}.{path}").update(period=str(year), value=value)
    sim.tax_benefit_system.reset_parameter_caches()
    sim.reset_calculations()
    return parameters(str(year)).gov.hmrc.income_tax.rates.scotland.rates


@pytest.mark.parametrize(
    "year, changes, first_rates",
    [
        # Without the starter band the Scottish scale in force lists the basic
        # rate first and the intermediate rate, 21%, second.
        (2025, {"scotland.rates[0].rate": None}, [0.2, 0.21]),
        # Scotland had no starter rate in 2017-18. This reform adds one.
        (
            2017,
            {
                "scotland.rates[0].threshold": 0,
                "scotland.rates[0].rate": 0.19,
                "scotland.rates[1].threshold": 2_000,
            },
            [0.19, 0.2],
        ),
    ],
)
def test_a_starter_rate_reform_leaves_the_scottish_basic_rate(
    year, changes, first_rates
):
    sim = simulate(["SCOTLAND"], [20_000])
    before = {variable: sim.calculate(variable, year)[0] for variable in READERS}
    assert reform(sim, year, changes).rates[:2] == first_rates
    for variable in READERS:
        assert sim.calculate(variable, year)[0] == before[variable], variable


@pytest.mark.parametrize("removed", ["rate", "threshold"])
@pytest.mark.parametrize(
    "year, allowance, week", [(2016, 11_000, 301.73), (2017, 11_500, 305.70)]
)
def test_a_reform_that_removes_the_scottish_basic_band(year, allowance, week, removed):
    # The 40% band then starts at zero. For ESA (SI 2008/794 reg. 99) £21,000 of
    # profit less 40% of what is above the allowance, and Class 4 and Class 2:
    # 2016-17: (21,000 - 4,000 - 1,164.60 - 145.60) / 52 = £301.73;
    # 2017-18: (21,000 - 3,800 - 1,155.24 - 148.20) / 52 = £305.70.
    sim = simulate(["SCOTLAND"], [21_000])
    sim.set_input("personal_allowance", year, [allowance])
    reform(
        sim,
        year,
        {f"scotland.rates[1].{removed}": None, "scotland.rates[3].threshold": 0},
    )
    weekly = sim.calculate("esa_exempt_work_earnings", year)[0]
    assert weekly == pytest.approx(week, abs=0.01)
    for variable in READERS:
        assert np.isfinite(sim.calculate(variable, year)).all(), variable


@pytest.mark.parametrize("removed", ["rate", "threshold"])
def test_without_the_basic_band_the_next_one_counts_from_2018(removed):
    # Starter rate 19%, then the intermediate 21% in the basic band's place.
    sim = simulate(["SCOTLAND"], [20_000])
    left = reform(sim, 2025, {f"scotland.rates[1].{removed}": None})
    assert left.rates[:2] == [0.19, 0.21]
    rate = sim.calculate("marriage_allowance_appropriate_percentage", 2025)[0]
    assert rate == pytest.approx(0.21)


@pytest.mark.parametrize("year", [2016, 2017])
def test_the_uk_basic_rate_counts_if_no_scottish_band_is_left(year):
    sim = simulate(["SCOTLAND"], [21_000])
    left = reform(
        sim, year, {f"scotland.rates[{i}].threshold": None for i in (1, 3, 4)}
    )
    assert left.rates == []
    rate = sim.calculate("marriage_allowance_appropriate_percentage", year)[0]
    assert rate == pytest.approx(0.2)
    for variable in ["earned_income_tax", "pension_credit_self_employment_deductions"]:
        assert np.isfinite(sim.calculate(variable, year)).all(), variable


@pytest.mark.parametrize("year", [2015, 2016])
def test_a_uk_basic_rate_reform_reaches_scottish_traders(year):
    sim = simulate(["SCOTLAND", "ENGLAND"], [21_000])
    before = {variable: sim.calculate(variable, year)[0] for variable in READERS}
    reform(sim, year, {"uk[0].rate": 0.22})
    for variable in READERS:
        scottish, english = sim.calculate(variable, year)
        assert scottish == english != before[variable], variable
