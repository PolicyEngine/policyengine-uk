"""Domestic top-up tax, the UK's Pillar Two charge (#3055).

``firm_domestic_top_up_tax`` is a term of ``firm_tax`` and ``firm_only_tax``,
and not of ``firm_borne_tax``. The in-scope flag defaults to false, the excess
profit to 0 and the effective tax rate to the minimum rate, so with the inputs
unset nothing may move, even under a reform to the minimum rate.
``firm_tax_change_total`` needs a dataset, so the tests that read it build
one.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
FIRM_WEIGHTS = [5.0, 7.0]
TAX = "firm_domestic_top_up_tax"
INPUTS = {
    "firm_pillar_two_in_scope": False,
    "firm_pillar_two_excess_profit": 0,
}
TOTALS = ("firm_tax", "firm_only_tax")
MINIMUM_RATE = "gov.hmrc.pillar_two.minimum_rate"


def minimum_rate_reform(rate):
    return {MINIMUM_RATE: {ALWAYS: rate}}


CT_REFORM = {"gov.hmrc.corporation_tax.main_rate": {ALWAYS: 0.3}}

# The large company is in scope, with 1bn of UK excess profit taxed at 10%.
PILLAR_TWO = {
    "firm_pillar_two_in_scope": [True, False],
    "firm_pillar_two_excess_profit": [1_000_000_000.0, 0.0],
    "firm_pillar_two_effective_tax_rate": [0.1, 0.0],
}


def dataset(firm_columns=None) -> UKSingleYearDataset:
    """Two households and two companies: one with 1,000,000 of profits and,
    if ``firm_columns`` supplies them, Pillar Two inputs, and one with
    40,000 of profits."""
    firm = pd.DataFrame(
        {
            "firm_id": [1, 2],
            "firm_weight": FIRM_WEIGHTS,
            "firm_taxable_trading_profit": [1_000_000.0, 40_000.0],
            **(firm_columns or {}),
        }
    )
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [30, 50],
                "employment_income": [20_000.0, 60_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [100.0, 200.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
                "corporate_sector_wealth": [100_000.0, 200_000.0],
            }
        ),
        firm=firm,
        fiscal_year=YEAR,
    )


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


class NeutraliseTopUpTax(Reform):
    def apply(self):
        self.neutralize_variable(TAX)


# With the inputs unset


@pytest.mark.parametrize(
    "reform",
    [None, minimum_rate_reform(0.16), minimum_rate_reform(0.25)],
    ids=["no_reform", "rate_16", "rate_25"],
)
def test_without_inputs_nothing_changes(reform):
    """With every input unset, a reform to the minimum rate moves neither
    firm total nor the weighted change, and firm_borne_tax is 0."""
    simulation = Microsimulation(dataset=dataset(), reform=reform)
    for sim in (simulation, simulation.baseline):
        assert values(sim, "firm_borne_tax").tolist() == [0, 0]
        assert values(sim, TAX).tolist() == [0, 0]
    for variable in TOTALS:
        assert (
            values(simulation, variable).tolist()
            == values(simulation.baseline, variable).tolist()
        )
    assert values(simulation, "firm_tax_change_total").tolist() == [0, 0]


@pytest.mark.parametrize("variable", TOTALS)
def test_totals_match_a_system_without_the_tax(variable):
    situation = {
        "firms": {
            "company": {
                "firm_taxable_trading_profit": {YEAR: 1_000_000},
                "firm_paybill": {YEAR: 400_000},
                "firm_employees": {YEAR: 10},
            },
            "bank": {
                "firm_is_bank": {YEAR: True},
                "firm_taxable_trading_profit": {YEAR: 200_000_000},
            },
        }
    }
    unset = Simulation(situation=situation)
    without = Simulation(situation=situation, reform=NeutraliseTopUpTax)
    assert values(unset, variable).sum() > 0
    assert np.array_equal(values(unset, variable), values(without, variable))


def test_without_inputs_a_ct_reform_changes_the_total_as_before():
    """The corporation tax rise alone: 5% x 1,000,000 = 50,000 for the large
    company and 0 for the small one at 19%, weighted 5 x 50,000 = 250,000."""
    simulation = Microsimulation(dataset=dataset(), reform=CT_REFORM)
    assert values(simulation, "firm_tax_change_total") == pytest.approx(
        [250_000, 250_000], abs=0.01
    )


@pytest.mark.parametrize("rate", [0.16, 0.155, 0.17, 0.2, 0.25])
def test_unset_rate_gives_no_top_up_under_a_rate_reform(rate):
    """In scope with 1bn of excess profit but no effective tax rate supplied:
    the rate defaults to the reformed minimum rate, so the top-up is exactly
    0, with no float32 rounding left over."""
    situation = {
        "firms": {
            "group": {
                "firm_pillar_two_in_scope": {YEAR: True},
                "firm_pillar_two_excess_profit": {YEAR: 1_000_000_000},
            }
        }
    }
    simulation = Simulation(situation=situation, reform=minimum_rate_reform(rate))
    assert values(simulation, TAX).tolist() == [0]
    assert values(simulation, "firm_pillar_two_effective_tax_rate") == (
        pytest.approx([rate])
    )


# With the inputs supplied


def test_the_tax_lands_in_both_totals_and_not_in_borne_tax():
    with_inputs = Microsimulation(dataset=dataset(PILLAR_TWO))
    without = Microsimulation(dataset=dataset())
    # (15% - 10%) x 1bn = 50m for the large company; the other is out of
    # scope.
    assert values(with_inputs, TAX) == pytest.approx([50_000_000, 0], abs=10)
    assert values(with_inputs, "firm_borne_tax").tolist() == [0, 0]
    for variable in TOTALS:
        assert values(with_inputs, variable) - values(
            without, variable
        ) == pytest.approx([50_000_000, 0], abs=10)


def test_a_minimum_rate_rise_reaches_the_change_total():
    """16% rather than 15%: 1% x 1bn = 10m more for the large company,
    weighted 5 x 10m = 50m."""
    simulation = Microsimulation(
        dataset=dataset(PILLAR_TWO), reform=minimum_rate_reform(0.16)
    )
    change = values(simulation, TAX) - values(simulation.baseline, TAX)
    assert change == pytest.approx([10_000_000, 0], abs=10)
    assert values(simulation, "firm_tax_change_total") == pytest.approx(
        [50_000_000, 50_000_000], abs=50
    )


def test_a_missing_rate_takes_the_minimum_rate_and_0_15_does_not():
    """Both firms in scope with 1bn of excess profit, under a 16% minimum
    rate. The missing (NaN) rate takes the reformed minimum rate, so no
    top-up; a rate filled at 0.15 gives 1% x 1bn = 10m, weighted 7 x 10m =
    70m."""
    columns = {
        "firm_pillar_two_in_scope": [True, True],
        "firm_pillar_two_excess_profit": [1_000_000_000.0, 1_000_000_000.0],
        "firm_pillar_two_effective_tax_rate": [np.nan, 0.15],
    }
    simulation = Microsimulation(
        dataset=dataset(columns), reform=minimum_rate_reform(0.16)
    )
    assert values(simulation, TAX) == pytest.approx([0, 10_000_000], abs=20)
    assert values(simulation, TAX)[0] == 0
    assert values(simulation.baseline, TAX).tolist() == [0, 0]
    assert values(simulation, "firm_tax_change_total") == pytest.approx(
        [70_000_000, 70_000_000], abs=200
    )


def test_none_takes_the_minimum_rate_and_leaving_the_rate_out_takes_0():
    """Three firms in scope with 1bn of excess profit, in one situation. One
    supplies 10%: (15% - 10%) x 1bn = 50m. One gives None, so its rate is the
    minimum rate and there is no top-up. One leaves the rate out while
    another firm supplies it, so it takes the default, 0%: 15% x 1bn =
    150m."""
    in_scope = {
        "firm_pillar_two_in_scope": {YEAR: True},
        "firm_pillar_two_excess_profit": {YEAR: 1_000_000_000},
    }
    rate = "firm_pillar_two_effective_tax_rate"
    simulation = Simulation(
        situation={
            "firms": {
                "supplied": {**in_scope, rate: {YEAR: 0.1}},
                "unknown": {**in_scope, rate: {YEAR: None}},
                "left_out": in_scope,
            }
        }
    )
    assert values(simulation, TAX) == pytest.approx(
        [50_000_000, 0, 150_000_000], abs=20
    )


def test_commencement_turns_the_tax_on_from_2024():
    situation = {
        "firms": {
            "group": {
                "firm_pillar_two_in_scope": {2023: True, 2024: True},
                "firm_pillar_two_excess_profit": {2023: 100_000_000, 2024: 100_000_000},
                "firm_pillar_two_effective_tax_rate": {2023: 0.1, 2024: 0.1},
            }
        }
    }
    # A minimum rate reform over every year does not switch it on in 2023.
    simulation = Simulation(situation=situation, reform=minimum_rate_reform(0.2))
    assert values(simulation, TAX, 2023).tolist() == [0]
    # (20% - 10%) x 100m = 10m in 2024-25.
    assert values(simulation, TAX, 2024) == pytest.approx([10_000_000], abs=10)


# Parameters and inputs


@pytest.fixture(scope="module")
def system():
    return CountryTaxBenefitSystem()


def test_fiscal_year_values_at_1_january_instants(system):
    """After fiscal year conversion a 1 January instant reads the value at 30
    April of that year: the domestic top-up tax is off in 2023 and on from
    2024."""
    p = system.parameters.gov.hmrc.pillar_two
    for year in (2024, 2025, 2026):
        assert p.minimum_rate(f"{year}-01-01") == pytest.approx(0.15)
    assert not p.in_effect.domestic_top_up_tax("2023-01-01")
    assert p.in_effect.domestic_top_up_tax("2024-01-01")


def test_receipts_are_a_forecast_with_no_outturn(system):
    """The OBR forecasts each top-up tax on a line of its own. No outturn was
    found, so there is no ``receipts`` node."""
    statistics = system.parameters.gov.hmrc.pillar_two.statistics
    assert set(statistics.children) == {"forecast"}
    assert set(statistics.forecast.children) == {
        "domestic_top_up_tax",
        "multinational_top_up_tax",
    }
    assert statistics.forecast.multinational_top_up_tax("2027-01-01") == 367_608_824
    forecast = statistics.forecast.domestic_top_up_tax
    assert forecast("2027-01-01") == 146_956_429
    assert forecast.metadata["economy"] is False
    (reference,) = forecast.metadata["reference"]
    assert "Pillar 2: Domestic top-up tax" in reference["title"]
    assert "October 2026" in reference["title"]
    assert reference["href"].startswith("https://obr.uk/efo/")


def test_inputs_are_hidden_with_inert_defaults(system):
    for name, default in INPUTS.items():
        variable = system.variables[name]
        assert variable.entity.key == "firm"
        assert variable.hidden_input
        assert variable.default_value == default, name
    rate = system.variables["firm_pillar_two_effective_tax_rate"]
    assert rate.hidden_input and rate.formulas
