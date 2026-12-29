"""Gate for the economic crime levy on the firm.

firm_economic_crime_levy is firm_aml_regulated_share, clipped to between 0
and 1, times the amount for the band of firm_economic_crime_levy_uk_revenue
(Finance Act 2022 ss.54 and 55). Both inputs default to 0, so with them unset
nothing may move, even under a reform to the amounts. Households pay nothing
like it, so a reform to the amounts may not move any household variable.

These tests hold whether or not firm_economic_crime_levy has been added to
firm_tax and firm_only_tax: they compare the totals only where no firm
supplies the inputs.
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
AMOUNT = "gov.hmrc.economic_crime_levy.amount"
BAND_B = f"{AMOUNT}[2].amount"
REFORM_BAND_B = 50_000
REFORM = {BAND_B: {ALWAYS: REFORM_BAND_B}}
TOTALS = ("firm_tax", "firm_only_tax")
YEARS = range(2021, 2028)

# (regulated share, UK revenue) for each firm.
LEVY_FIRMS = [(1, 40_000_000), (1, 750_000_000), (0.5, 40_000_000), (0, 40_000_000)]
# Amount by year for £40m revenue (band B / large) and £750m (band C / large).
LARGE = {2021: 0, 2022: 36_000, 2023: 36_000, 2024: 36_000, 2025: 36_000}
LARGE.update({2026: 36_000, 2027: 36_000})
AT_750M = {**LARGE, 2026: 500_000, 2027: 500_000}

FIRMS_WITHOUT_INPUTS = {
    "company": {
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 10},
        "firm_standard_rated_supplies": {YEAR: 2_000_000},
        "firm_turnover": {YEAR: 40_000_000},
    },
    "sole_trader": {
        "firm_legal_form": {YEAR: "SOLE_TRADER"},
        "firm_taxable_trading_profit": {YEAR: 60_000},
    },
}
FIRMS_WITH_INPUTS = {
    f"firm_{index}": {
        "firm_aml_regulated_share": {year: share for year in YEARS},
        "firm_economic_crime_levy_uk_revenue": {year: revenue for year in YEARS},
    }
    for index, (share, revenue) in enumerate(LEVY_FIRMS)
}
ADULT = {"age": {YEAR: 40}, "employment_income": {YEAR: 30_000}}


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


# With the inputs unset


@pytest.fixture(scope="module")
def unset():
    return Simulation(situation={"firms": FIRMS_WITHOUT_INPUTS}, reform=REFORM)


def test_levy_is_zero_with_the_inputs_unset(unset):
    """Turnover is not read: a firm with £40m turnover pays nothing."""
    assert values(unset.baseline, "firm_economic_crime_levy").tolist() == [0, 0]
    assert values(unset, "firm_economic_crime_levy").tolist() == [0, 0]


@pytest.mark.parametrize("variable", TOTALS)
def test_a_reform_leaves_totals_unchanged_with_the_inputs_unset(unset, variable):
    baseline = values(unset.baseline, variable)
    assert baseline.sum() > 0
    assert np.array_equal(values(unset, variable), baseline)


def test_a_reform_leaves_the_weighted_change_at_zero_with_the_inputs_unset(unset):
    """firm_tax_change_total is 0 in any situation, so call its helper."""
    firms = _firms(unset)
    assert firms is not None and firms.count == len(FIRMS_WITHOUT_INPUTS)
    for variable in ("firm_only_tax", "firm_economic_crime_levy"):
        change = _weighted_change(firms, _firms(unset.baseline), variable, YEAR)
        assert change == 0, variable


# With the inputs supplied, beside a household


@pytest.fixture(scope="module")
def levy():
    return Simulation(
        situation={
            "people": {"adult": ADULT},
            "benunits": {"benunit": {"members": ["adult"]}},
            "households": {"household": {"members": ["adult"]}},
            "firms": FIRMS_WITH_INPUTS,
        },
        reform=REFORM,
    )


@pytest.mark.parametrize("year", YEARS)
def test_levy_is_share_times_the_band_amount(levy, year):
    assert values(levy.baseline, "firm_economic_crime_levy", year) == pytest.approx(
        [LARGE[year], AT_750M[year], 0.5 * LARGE[year], 0]
    )


def test_a_band_b_reform_moves_only_band_b_firms(levy):
    change = values(levy, "firm_economic_crime_levy") - values(
        levy.baseline, "firm_economic_crime_levy"
    )
    increase = REFORM_BAND_B - 36_000
    assert change == pytest.approx([increase, 0, 0.5 * increase, 0])


@pytest.mark.parametrize(
    "variable", ("gov_tax", "household_tax", "household_net_income")
)
def test_a_reform_moves_no_household_variable(levy, variable):
    assert np.array_equal(values(levy, variable), values(levy.baseline, variable))


def test_the_household_pays_tax(levy):
    """So the comparison above is not of zero with zero."""
    assert values(levy.baseline, "gov_tax").sum() > 0


# Parameters


@pytest.fixture(scope="module")
def amount():
    return CountryTaxBenefitSystem().parameters.get_child(AMOUNT)


@pytest.mark.parametrize(
    "year, expected",
    (
        # Revenue at £0, each band top and above £1bn.
        (2022, [0, 0, 10_000, 36_000, 36_000, 250_000]),
        (2023, [0, 0, 10_000, 36_000, 36_000, 250_000]),
        (2024, [0, 0, 10_000, 36_000, 36_000, 500_000]),
        (2025, [0, 0, 10_000, 36_000, 36_000, 500_000]),
        (2026, [0, 0, 10_200, 36_000, 500_000, 1_000_000]),
        (2027, [0, 0, 10_200, 36_000, 500_000, 1_000_000]),
    ),
)
def test_amounts_by_band_and_year(amount, year, expected):
    revenue = np.array([0, 10.2e6, 36e6, 500e6, 1e9, 2e9])
    scale = amount(f"{year}-01-01")
    assert scale.calc(revenue, right=True).tolist() == expected
