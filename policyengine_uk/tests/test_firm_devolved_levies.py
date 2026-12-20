"""Gate for Scottish landfill tax, Welsh landfill disposals tax and Scottish
aggregates tax.

Each is the tonnes a firm already supplies for the UK tax (landfill_tax or
aggregates_levy) times its own rate, for a firm whose firm_region is that
nation. The devolved tax starts on the day the UK tax stops there, so in every
year exactly one of the pair charges. With the tonnes unset, and for firms in
England and Northern Ireland at any tonnage, nothing may move, even under a
reform to every devolved rate.

These tests hold whether or not the three taxes have been added to firm_tax
and firm_only_tax: they compare the totals only where no devolved tax is due.
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)

YEAR = 2026
YEARS = range(2015, 2028)
ALWAYS = "2010-01-01.2035-12-31"
DEVOLVED = (
    "scottish_landfill_tax",
    "landfill_disposals_tax",
    "scottish_aggregates_tax",
)
UK_TAXES = ("landfill_tax", "aggregates_levy")
TOTALS = ("firm_tax", "firm_only_tax")
NATIONS = ("LONDON", "NORTHERN_IRELAND", "SCOTLAND", "WALES")
STANDARD, LOWER, AGGREGATE = 1_000, 100, 10_000

# One reform per rate parameter, the tax it should move and the tonnes it is
# charged on.
RATE_REFORMS = {
    "gov.revenue_scotland.landfill_tax.rate.standard": (
        "scottish_landfill_tax",
        STANDARD,
    ),
    "gov.revenue_scotland.landfill_tax.rate.lower": ("scottish_landfill_tax", LOWER),
    "gov.wra.landfill_disposals_tax.rate.standard": (
        "landfill_disposals_tax",
        STANDARD,
    ),
    "gov.wra.landfill_disposals_tax.rate.lower": ("landfill_disposals_tax", LOWER),
    "gov.revenue_scotland.aggregates_tax.rate": ("scottish_aggregates_tax", AGGREGATE),
}
NEW_RATE = 500
ALL_RATES_REFORM = {path: {ALWAYS: NEW_RATE} for path in RATE_REFORMS}


def operator(region, sign=1, years=YEARS):
    return {
        "firm_region": {year: region for year in years},
        "firm_landfill_tonnes_standard_rate": {y: sign * STANDARD for y in years},
        "firm_landfill_tonnes_lower_rate": {y: sign * LOWER for y in years},
        "firm_aggregates_levy_tonnes": {y: sign * AGGREGATE for y in years},
    }


OPERATORS = {region.lower(): operator(region) for region in NATIONS}

# Firms no devolved tax can reach: no tonnes in Scotland and Wales, and tonnes
# in England and Northern Ireland.
FIRMS_OUT_OF_REACH = {
    "scottish_company": {
        "firm_region": {YEAR: "SCOTLAND"},
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 10},
        "firm_standard_rated_supplies": {YEAR: 2_000_000},
    },
    "welsh_sole_trader": {
        "firm_region": {YEAR: "WALES"},
        "firm_legal_form": {YEAR: "SOLE_TRADER"},
        "firm_taxable_trading_profit": {YEAR: 60_000},
    },
    "english_operator": operator("LONDON", years=(YEAR,)),
    "northern_irish_operator": operator("NORTHERN_IRELAND", years=(YEAR,)),
}


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


@pytest.fixture(scope="module")
def parameters():
    return CountryTaxBenefitSystem().parameters


# Where no devolved tax is due


@pytest.fixture(scope="module")
def out_of_reach():
    return Simulation(situation={"firms": FIRMS_OUT_OF_REACH}, reform=ALL_RATES_REFORM)


@pytest.mark.parametrize("variable", DEVOLVED)
def test_devolved_taxes_are_zero_out_of_reach(out_of_reach, variable):
    assert values(out_of_reach.baseline, variable).tolist() == [0, 0, 0, 0]
    assert values(out_of_reach, variable).tolist() == [0, 0, 0, 0]


@pytest.mark.parametrize("variable", (*TOTALS, *UK_TAXES))
def test_a_devolved_rate_reform_changes_nothing_out_of_reach(out_of_reach, variable):
    baseline = values(out_of_reach.baseline, variable)
    assert baseline.sum() > 0
    assert np.array_equal(values(out_of_reach, variable), baseline)


def test_weighted_change_is_zero_out_of_reach(out_of_reach):
    """firm_tax_change_total is 0 in any situation, so call its helper."""
    firms, baseline = _firms(out_of_reach), _firms(out_of_reach.baseline)
    assert firms is not None and firms.count == len(FIRMS_OUT_OF_REACH)
    for variable in ("firm_only_tax", *DEVOLVED):
        assert _weighted_change(firms, baseline, variable, YEAR) == 0, variable


# With tonnes in every nation


@pytest.fixture(scope="module")
def operators():
    return Simulation(situation={"firms": OPERATORS}, reform=ALL_RATES_REFORM)


@pytest.mark.parametrize("year", YEARS)
def test_exactly_one_tax_charges_each_firm(operators, year):
    baseline = operators.baseline
    scotland, wales = NATIONS.index("SCOTLAND"), NATIONS.index("WALES")
    uk = values(baseline, "landfill_tax", year) > 0
    slft = values(baseline, "scottish_landfill_tax", year) > 0
    ldt = values(baseline, "landfill_disposals_tax", year) > 0
    assert (uk.astype(int) + slft + ldt == 1).all()
    assert slft.nonzero()[0].tolist() == [scotland]
    assert ldt.nonzero()[0].tolist() == ([wales] if year >= 2018 else [])
    levy = values(baseline, "aggregates_levy", year) > 0
    sat = values(baseline, "scottish_aggregates_tax", year) > 0
    assert (levy.astype(int) + sat == 1).all()
    assert sat.nonzero()[0].tolist() == ([scotland] if year >= 2026 else [])


@pytest.mark.parametrize("year", (2025, 2026, 2027))
def test_taxes_are_tonnes_times_rates(operators, parameters, year):
    baseline = operators.baseline
    gov = parameters(f"{year}-01-01").gov
    slft = gov.revenue_scotland.landfill_tax.rate
    ldt = gov.wra.landfill_disposals_tax.rate
    expected = {
        "scottish_landfill_tax": [
            0,
            0,
            STANDARD * slft.standard + LOWER * slft.lower,
            0,
        ],
        "landfill_disposals_tax": [
            0,
            0,
            0,
            STANDARD * ldt.standard + LOWER * ldt.lower,
        ],
        "scottish_aggregates_tax": [
            0,
            0,
            AGGREGATE * gov.revenue_scotland.aggregates_tax.rate,
            0,
        ],
    }
    for variable, amounts in expected.items():
        assert values(baseline, variable, year) == pytest.approx(amounts, rel=1e-6), (
            variable
        )


def test_a_devolved_rate_reform_leaves_the_uk_taxes_alone(operators):
    for variable in UK_TAXES:
        assert np.array_equal(
            values(operators, variable), values(operators.baseline, variable)
        ), variable


@pytest.mark.parametrize("path", sorted(RATE_REFORMS))
def test_a_rate_reform_moves_only_its_own_tax(path, operators):
    target, tonnes = RATE_REFORMS[path]
    simulation = Simulation(
        situation={"firms": OPERATORS}, reform={path: {ALWAYS: NEW_RATE}}
    )
    baseline = operators.baseline
    rate = simulation.baseline.tax_benefit_system.parameters.get_child(path)
    change = values(simulation, target) - values(baseline, target)
    assert change.sum() == pytest.approx(
        tonnes * (NEW_RATE - rate(f"{YEAR}-01-01")), rel=1e-5
    )
    assert (change != 0).sum() == 1
    for variable in (*DEVOLVED, *UK_TAXES):
        if variable != target:
            assert np.array_equal(
                values(simulation, variable), values(baseline, variable)
            ), variable


def test_negative_tonnes_count_as_zero():
    simulation = Simulation(
        situation={
            "firms": {
                region.lower(): operator(region, sign=-1, years=(YEAR,))
                for region in NATIONS
            }
        }
    )
    for variable in DEVOLVED:
        assert values(simulation, variable).tolist() == [0, 0, 0, 0], variable


# Parameters


@pytest.mark.parametrize(
    "path, first_year",
    [
        ("gov.revenue_scotland.landfill_tax.rate.standard", 2015),
        ("gov.revenue_scotland.landfill_tax.rate.lower", 2015),
        ("gov.wra.landfill_disposals_tax.rate.standard", 2018),
        ("gov.wra.landfill_disposals_tax.rate.lower", 2018),
        ("gov.revenue_scotland.aggregates_tax.rate", 2026),
    ],
)
def test_rates_are_zero_until_the_tax_starts(parameters, path, first_year):
    rate = parameters.get_child(path)
    for year in (2000, first_year - 1):
        assert rate(f"{year}-01-01") == 0
    for year in range(first_year, 2028):
        assert rate(f"{year}-01-01") > 0


@pytest.mark.parametrize("year", YEARS)
def test_devolved_rates_equal_the_uk_rates_except_the_2025_welsh_lower_rate(
    parameters, year
):
    """Each Order and set of Regulations matches the UK rates of its year, but
    for WSI 2025/152, which sets a £6.30 lower rate against £4.05."""
    gov = parameters(f"{year}-01-01").gov
    uk = gov.hmrc.landfill_tax.rate
    scotland = gov.revenue_scotland.landfill_tax.rate
    assert (scotland.standard, scotland.lower) == (uk.standard, uk.lower)
    wales = gov.wra.landfill_disposals_tax.rate
    if year >= 2018:
        assert wales.standard == uk.standard
        assert wales.lower == (6.3 if year == 2025 else uk.lower)
    if year >= 2026:
        assert gov.revenue_scotland.aggregates_tax.rate == gov.hmrc.aggregates_levy.rate


@pytest.mark.parametrize(
    "path, amounts",
    [
        (
            "gov.revenue_scotland.landfill_tax.statistics.net_tax_declared",
            {2024: 55_900_000, 2025: 56_000_000},
        ),
        (
            "gov.wra.landfill_disposals_tax.statistics.tax_due",
            {
                2018: 48_400_000,
                2019: 36_900_000,
                2020: 31_900_000,
                2021: 45_000_000,
                2022: 42_100_000,
                2023: 29_400_000,
                2024: 30_800_000,
                2025: 31_800_000,
            },
        ),
    ],
)
def test_outturn_statistics_are_outside_the_economy(parameters, path, amounts):
    parameter = parameters.get_child(path)
    assert parameter.metadata["economy"] is False
    assert parameter.metadata["reference"]
    for year, amount in amounts.items():
        assert parameter(f"{year}-01-01") == amount
