"""Gate for the annual tax on enveloped dwellings (ATED) paid by firms.

firm_annual_tax_on_enveloped_dwellings is the sum over six value bands of the
firm's chargeable dwelling-years times the band's annual chargeable amount
(Finance Act 2013 s.99(4)). The six inputs default to 0, so with them unset
the tax is 0 and nothing may move, even under a reform to an amount.

Finance Act 2013 s.101 indexes each amount every 1 April by the previous
September's CPI rise, rounded down to £50, with no rise when prices fall. The
parameters carry that rule as uprating metadata for the years after the last
stated amount. The test below applies it to the 2016-17 amounts alone and
checks that it reproduces every enacted amount from 2017-18 to 2027-28.

These tests hold whether or not the tax has been added to firm_tax and
firm_only_tax: they compare the totals only where no firm supplies a
dwelling-year.
"""

from fractions import Fraction

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.tax_benefit_system import (
    process_parameter_tree,
    statutory_parameters,
)
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
TAX = "firm_annual_tax_on_enveloped_dwellings"
NODE = "gov.hmrc.annual_tax_on_enveloped_dwellings.annual_chargeable_amount"
BANDS = ("500k_to_1m", "1m_to_2m", "2m_to_5m", "5m_to_10m", "10m_to_20m", "over_20m")
TOTALS = ("firm_tax", "firm_only_tax")
REFORMED_PATH = f"{NODE}.band_1m_to_2m"
REFORMED_AMOUNT = 20_000

# Annual chargeable amounts for the chargeable period beginning 1 April of
# each year: 2016-17 to 2024-25 from HMRC's historic amounts page, 2025-26 from
# SI 2025/364, 2026-27 from SI 2026/156, and 2027-28 as set by s.101 from
# September 2026 CPI (order not yet made).
ENACTED = {
    2016: (3_500, 7_000, 23_350, 54_450, 109_050, 218_200),
    2017: (3_500, 7_050, 23_550, 54_950, 110_100, 220_350),
    2018: (3_600, 7_250, 24_250, 56_550, 113_400, 226_950),
    2019: (3_650, 7_400, 24_800, 57_900, 116_100, 232_350),
    2020: (3_700, 7_500, 25_200, 58_850, 118_050, 236_250),
    2021: (3_700, 7_500, 25_300, 59_100, 118_600, 237_400),
    2022: (3_800, 7_700, 26_050, 60_900, 122_250, 244_750),
    2023: (4_150, 8_450, 28_650, 67_050, 134_550, 269_450),
    2024: (4_400, 9_000, 30_550, 71_500, 143_550, 287_500),
    2025: (4_450, 9_150, 31_050, 72_700, 145_950, 292_350),
    2026: (4_600, 9_450, 32_200, 75_450, 151_450, 303_450),
    2027: (4_750, 9_750, 33_300, 78_050, 156_750, 314_050),
}
# Years after the last stated amount checked against s.101's own arithmetic.
PROJECTED_YEARS = range(2028, 2036)


def input_name(band):
    return f"firm_ated_dwelling_years_{band}"


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


# Indexation


@pytest.fixture(scope="module")
def indexed_from_2016():
    """The parameters with each band holding only its 2016-17 amount, after
    projection (uprating) and before annualisation."""
    parameters = statutory_parameters()
    for band in BANDS:
        leaf = parameters.get_child(f"{NODE}.band_{band}")
        leaf.values_list = [
            value for value in leaf.values_list if value.instant_str < "2017-01-01"
        ]
        assert [value.instant_str for value in leaf.values_list] == ["2016-04-01"]
    projected, _ = process_parameter_tree(parameters, annualise=False)
    return projected


@pytest.mark.parametrize("year", sorted(ENACTED))
def test_indexation_from_2016_reproduces_every_enacted_amount(indexed_from_2016, year):
    amounts = [
        indexed_from_2016.get_child(f"{NODE}.band_{band}")(f"{year}-04-01")
        for band in BANDS
    ]
    assert amounts == list(ENACTED[year])


def test_projected_amounts_follow_section_101(indexed_from_2016):
    """Each amount after 2027-28 is the previous one times one plus the
    previous September's CPI rise, as a decimal, rounded down to £50."""
    rise = indexed_from_2016.gov.economic_assumptions.yoy_growth.september_cpi_uprating
    for band in BANDS:
        leaf = indexed_from_2016.get_child(f"{NODE}.band_{band}")
        previous = Fraction(leaf("2027-04-01"))
        for year in PROJECTED_YEARS:
            factor = 1 + Fraction(str(rise(f"{year}-01-01")))
            expected = (previous * factor) // 50 * 50
            assert leaf(f"{year}-04-01") == expected, (band, year)
            previous = expected


@pytest.fixture(scope="module")
def system():
    return CountryTaxBenefitSystem()


def test_current_law_amounts_by_fiscal_year(system):
    parameters = system.parameters
    for year, amounts in ENACTED.items():
        assert [
            parameters.get_child(f"{NODE}.band_{band}")(f"{year}-01-01")
            for band in BANDS
        ] == list(amounts), year


# With the inputs unset

FIRMS_WITHOUT_INPUTS = {
    "company": {
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 10},
        "firm_residential_flat_rate_consideration": {YEAR: 1_500_000},
    },
    "sole_trader": {
        "firm_legal_form": {YEAR: "SOLE_TRADER"},
        "firm_taxable_trading_profit": {YEAR: 60_000},
    },
}


@pytest.fixture(scope="module")
def unset():
    return Simulation(
        situation={"firms": FIRMS_WITHOUT_INPUTS},
        reform={REFORMED_PATH: {ALWAYS: REFORMED_AMOUNT}},
    )


def test_tax_is_zero_with_the_inputs_unset(unset):
    for simulation in (unset, unset.baseline):
        assert values(simulation, TAX).tolist() == [0, 0]


@pytest.mark.parametrize("variable", TOTALS)
def test_a_reform_leaves_totals_unchanged_with_the_inputs_unset(unset, variable):
    baseline = values(unset.baseline, variable)
    assert baseline.sum() > 0
    assert np.array_equal(values(unset, variable), baseline)


# With dwelling-years, beside a household

# The company holds a £1m-£2m dwelling all year and a £2m-£5m one for 90 of
# 365 days; the sole trader supplies a dwelling-year, which is not charged.
FIRMS_WITH_INPUTS = {
    "company": {
        input_name("1m_to_2m"): {YEAR: 1},
        input_name("2m_to_5m"): {YEAR: 90 / 365},
        "firm_weight": {YEAR: 3},
    },
    "sole_trader": {
        "firm_legal_form": {YEAR: "SOLE_TRADER"},
        input_name("1m_to_2m"): {YEAR: 1},
        "firm_weight": {YEAR: 50},
    },
}
HOUSEHOLD = {
    "people": {"adult": {"age": {YEAR: 40}, "employment_income": {YEAR: 40_000}}},
    "benunits": {"benunit": {"members": ["adult"]}},
    "households": {"household": {"members": ["adult"]}},
}


@pytest.fixture(scope="module")
def supplied():
    return Simulation(
        situation={**HOUSEHOLD, "firms": FIRMS_WITH_INPUTS},
        reform={REFORMED_PATH: {ALWAYS: REFORMED_AMOUNT}},
    )


def test_tax_is_dwelling_years_times_the_amounts(supplied):
    # 1 x 9,450 + 90 / 365 x 32,200; the sole trader pays 0.
    assert values(supplied.baseline, TAX) == pytest.approx(
        [9_450 + 90 / 365 * 32_200, 0], abs=0.01
    )
    assert values(supplied, TAX) == pytest.approx(
        [REFORMED_AMOUNT + 90 / 365 * 32_200, 0], abs=0.01
    )


def test_a_reform_moves_the_weighted_change(supplied):
    """3 firms x 1 dwelling-year x (20,000 - 9,450). firm_tax_change_total is
    0 in any situation, so call its helper."""
    change = _weighted_change(_firms(supplied), _firms(supplied.baseline), TAX, YEAR)
    assert change == pytest.approx(3 * (REFORMED_AMOUNT - 9_450), abs=0.01)


@pytest.mark.parametrize(
    "variable",
    (
        "firm_residential_stamp_duty_land_tax",
        "firm_stamp_duty_land_tax",
        "gov_tax",
        "household_tax",
        "household_net_income",
    ),
)
def test_a_reform_moves_nothing_else(supplied, variable):
    assert np.array_equal(
        values(supplied, variable), values(supplied.baseline, variable)
    ), variable


# Inputs


@pytest.mark.parametrize("band", BANDS)
def test_inputs_are_hidden_firm_inputs_defaulting_to_zero(system, band):
    variable = system.variables[input_name(band)]
    assert variable.entity.key == "firm"
    assert variable.definition_period == "year"
    assert variable.hidden_input
    assert variable.value_type is float
    assert variable.default_value == 0
    assert not variable.formulas
