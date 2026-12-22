"""Multinational top-up tax, the Pillar Two charge on a group's low-taxed
members abroad.

The in-scope flag defaults to false, the excess profit to 0 and the effective
tax rate to the minimum rate, so with the inputs unset nothing may move, even
under a reform to the minimum rate.

These tests hold whether or not firm_multinational_top_up_tax has been added
to firm_tax and firm_only_tax: they compare the totals only where no firm
supplies its inputs. A missing (NaN) rate is resolved when a firm table is
loaded, so the tests of it build a dataset.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)

YEAR = 2027
ALWAYS = "2020-01-01.2035-12-31"
TAX = "firm_multinational_top_up_tax"
DOMESTIC = "firm_domestic_top_up_tax"
SCOPE = "firm_pillar_two_in_scope"
EXCESS = "firm_pillar_two_multinational_excess_profit"
RATE = "firm_pillar_two_multinational_effective_tax_rate"
TOTALS = ("firm_tax", "firm_only_tax", "firm_borne_tax")
MINIMUM_RATE = "gov.hmrc.pillar_two.minimum_rate"
IN_EFFECT = "gov.hmrc.pillar_two.in_effect.multinational_top_up_tax"


def minimum_rate_reform(rate):
    return {MINIMUM_RATE: {ALWAYS: rate}}


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def group(excess_profit, effective_tax_rate, **other):
    return {
        SCOPE: {YEAR: True},
        EXCESS: {YEAR: excess_profit},
        RATE: {YEAR: effective_tax_rate},
        **{name: {YEAR: value} for name, value in other.items()},
    }


# The research's worked examples: a responsible member (£30m at 5%), one with
# an 80% inclusion ratio (£40m x 80% at 10%), undertaxed profits (£50m x 25%
# at 9%), and the three in one firm, whose rate is the weighted average.
EXAMPLES = {
    "responsible": (30_000_000, 0.05, 3_000_000),
    "part_owned": (32_000_000, 0.10, 1_600_000),
    "undertaxed": (12_500_000, 0.09, 750_000),
    "all_three": (74_500_000, 5.825 / 74.5, 5_350_000),
}
EXAMPLE_FIRMS = {
    name: group(excess_profit, rate, firm_weight=2)
    for name, (excess_profit, rate, _) in EXAMPLES.items()
}
# Also pays the domestic tax: (15% - 10%) x 200m = 10m.
BOTH_TAXES = group(
    30_000_000,
    0.05,
    firm_weight=2,
    firm_pillar_two_excess_profit=200_000_000,
    firm_pillar_two_effective_tax_rate=0.1,
)
# Two territories in one firm: 5% on £20m and 12% on £60m, so 10.25% on £80m.
TWO_TERRITORIES = group(80_000_000, (20 * 0.05 + 60 * 0.12) / 80)
# £100m at 5%, with £6m of domestic top-up tax abroad credited against the
# £10m top-up (s.194(4)), so the input is scaled by 4/10.
PART_CREDIT = group(40_000_000, 0.05)
# In scope with excess profit but no rate: None leaves the rate to its
# formula while other firms supply theirs (a firm that left it out would take
# the default, 0%).
NO_RATE = {SCOPE: {YEAR: True}, EXCESS: {YEAR: 1_000_000_000}, RATE: {YEAR: None}}

FIRMS = {
    **EXAMPLE_FIRMS,
    "both_taxes": BOTH_TAXES,
    "two_territories": TWO_TERRITORIES,
    "part_credit": PART_CREDIT,
    "no_rate": NO_RATE,
    "domestic_only": {
        name: value for name, value in BOTH_TAXES.items() if name not in (EXCESS, RATE)
    },
}
NAMES = list(FIRMS)


@pytest.fixture(scope="module")
def raised():
    """A 21% minimum rate, with its baseline at 15%."""
    return Simulation(situation={"firms": FIRMS}, reform=minimum_rate_reform(0.21))


@pytest.fixture(scope="module")
def cut():
    """A 10% minimum rate."""
    return Simulation(situation={"firms": FIRMS}, reform=minimum_rate_reform(0.10))


def of(simulation, firm, variable=TAX):
    return values(simulation, variable)[NAMES.index(firm)]


# With the inputs unset


def test_without_inputs_nothing_changes():
    situation = {
        "firms": {
            "company": {
                "firm_taxable_trading_profit": {YEAR: 1_000_000},
                "firm_paybill": {YEAR: 400_000},
                "firm_employees": {YEAR: 10},
            },
            "in_scope": {SCOPE: {YEAR: True}},
        }
    }
    simulation = Simulation(situation=situation, reform=minimum_rate_reform(0.25))
    baseline = simulation.baseline
    for sim in (simulation, baseline):
        assert values(sim, TAX).tolist() == [0, 0]
    assert values(baseline, "firm_tax").sum() > 0
    for variable in TOTALS:
        assert np.array_equal(values(simulation, variable), values(baseline, variable))


# With the inputs supplied


@pytest.mark.parametrize("example", EXAMPLES)
def test_worked_examples(raised, example):
    assert of(raised.baseline, example) == pytest.approx(EXAMPLES[example][2], abs=1)


def test_one_firm_with_all_three_charges_pays_their_sum(raised):
    parts = [of(raised.baseline, name) for name in list(EXAMPLES)[:3]]
    assert of(raised.baseline, "all_three") == pytest.approx(sum(parts), abs=1)


def test_the_domestic_top_up_tax_is_unchanged(raised):
    """(15% - 10%) x 200m = 10m with and without the multinational inputs."""
    baseline = raised.baseline
    assert of(baseline, "both_taxes", DOMESTIC) == pytest.approx(10_000_000, abs=10)
    assert of(baseline, "both_taxes", DOMESTIC) == of(
        baseline, "domestic_only", DOMESTIC
    )
    assert of(baseline, "domestic_only") == 0
    for example in EXAMPLES:
        assert of(baseline, example, DOMESTIC) == 0


def test_a_minimum_rate_reform_moves_both_taxes(raised):
    """6 points more: 6% x 200m = 12m of domestic tax and 6% x 30m = 1.8m of
    multinational tax."""
    for variable, change in ((DOMESTIC, 12_000_000), (TAX, 1_800_000)):
        assert of(raised, "both_taxes", variable) - of(
            raised.baseline, "both_taxes", variable
        ) == pytest.approx(change, abs=10)


def test_a_minimum_rate_reform_moves_the_weighted_change(raised):
    """6% x (2 x (30 + 32 + 12.5 + 74.5 + 30) + 80 + 40)m = 6% x 478m = 28.68m.
    firm_tax_change_total is 0 in any situation, so call its helper."""
    change = _weighted_change(_firms(raised), _firms(raised.baseline), TAX, YEAR)
    assert change == pytest.approx(28_680_000, abs=50)


def test_an_unset_rate_gives_no_top_up(raised, cut):
    """In scope with 1bn of excess profit but no effective tax rate: the rate
    follows the minimum rate, so the top-up is exactly 0."""
    for simulation in (raised.baseline, raised, cut):
        assert of(simulation, "no_rate") == 0


def test_minimum_rate_reforms_come_out_too_low_for_several_territories(raised, cut):
    """This locks in a documented limit, not the law. The inputs hold one
    average rate, so the baseline is exact and a reform to the minimum rate is
    not. A firm has territories at 5% (£20m) and 12% (£60m), and one at 20%
    (£40m) that the inputs leave out.

    - 15%: 10% x 20m + 3% x 60m = 3.8m, and the model gives 3.8m.
    - 10%: 5% x 20m = 1m, but the average of 10.25% is above 10%, so 0.
    - 21%: 16% x 20m + 9% x 60m + 1% x 40m = 9m, but the territory at 20% is
      missing, so (21% - 10.25%) x 80m = 8.6m.

    No territory here has a credit for a domestic top-up tax; with one, a cut
    can come out too high, as the next test shows.
    """
    assert of(raised.baseline, "two_territories") == pytest.approx(3_800_000, abs=5)
    assert of(cut, "two_territories") == 0
    assert of(raised, "two_territories") == pytest.approx(8_600_000, abs=5)


def test_minimum_rate_reforms_are_not_exact_with_a_part_credit(raised, cut):
    """This too locks in a documented limit, not the law. The credit for a
    domestic top-up tax abroad is a fixed £6m (s.194(4)), but scaling the
    excess profit makes it move with the rate.

    - 15%: 10% x 100m - 6m = 4m, and the model gives 10% x 40m = 4m.
    - 10%: the law gives max(5% x 100m - 6m, 0) = 0, and the model 5% x 40m =
      2m, too high.
    - 21%: the law gives 16% x 100m - 6m = 10m, and the model 16% x 40m =
      6.4m, too low.
    """
    assert of(raised.baseline, "part_credit") == pytest.approx(4_000_000, abs=5)
    assert of(cut, "part_credit") == pytest.approx(2_000_000, abs=5)
    assert of(raised, "part_credit") == pytest.approx(6_400_000, abs=5)


# The switch


def test_the_switch_turns_off_this_tax_only():
    simulation = Simulation(
        situation={"firms": FIRMS}, reform={IN_EFFECT: {ALWAYS: False}}
    )
    assert values(simulation, TAX).tolist() == [0] * len(FIRMS)
    assert np.array_equal(
        values(simulation, DOMESTIC), values(simulation.baseline, DOMESTIC)
    )


def test_commencement_turns_the_tax_on_from_2024():
    years = (2023, 2024)
    situation = {
        "firms": {
            "group": {
                SCOPE: {year: True for year in years},
                EXCESS: {year: 100_000_000 for year in years},
                RATE: {year: 0.1 for year in years},
            }
        }
    }
    # A minimum rate reform over every year does not switch it on in 2023.
    simulation = Simulation(situation=situation, reform=minimum_rate_reform(0.2))
    assert values(simulation, TAX, 2023).tolist() == [0]
    # (20% - 10%) x 100m = 10m in 2024-25.
    assert values(simulation, TAX, 2024) == pytest.approx([10_000_000], abs=10)


# A firm table


def dataset() -> UKSingleYearDataset:
    """One household and three firms in scope with 1bn of excess profit, with
    effective tax rates of 5%, missing and 0.15."""
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [30],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [100.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
            }
        ),
        firm=pd.DataFrame(
            {
                "firm_id": [1, 2, 3],
                "firm_weight": [5.0, 7.0, 3.0],
                SCOPE: [True, True, True],
                EXCESS: [1_000_000_000.0] * 3,
                RATE: [0.05, np.nan, 0.15],
            }
        ),
        fiscal_year=YEAR,
    )


def test_a_missing_rate_takes_the_minimum_rate_and_0_15_does_not():
    """A missing (NaN) rate takes the minimum rate, at the baseline and at
    16%, so it gives no top-up; a rate filled at 0.15 gives 1% x 1bn = 10m at
    16%."""
    simulation = Microsimulation(dataset=dataset(), reform=minimum_rate_reform(0.16))
    baseline = values(simulation.baseline, TAX)
    reform = values(simulation, TAX)
    assert baseline == pytest.approx([100_000_000, 0, 0], abs=50)
    assert reform == pytest.approx([110_000_000, 0, 10_000_000], abs=50)
    assert baseline[1] == reform[1] == 0


# Parameters and inputs


def test_parameters_and_inputs(raised):
    """After fiscal year conversion a 1 January instant reads the value at 30
    April of that year: the tax is off in 2023 and on from 2024."""
    system = raised.baseline.tax_benefit_system
    p = system.parameters.gov.hmrc.pillar_two
    assert not p.in_effect.multinational_top_up_tax("2023-01-01")
    for year in (2024, 2027, 2030):
        assert p.in_effect.multinational_top_up_tax(f"{year}-01-01")
    # No receipts forecast for this tax yet: #3176 adds one for the domestic
    # tax only, and the multinational line waits for a restack on this PR.
    statistics = p.children.get("statistics")
    forecast = statistics.children.get("forecast") if statistics else None
    assert forecast is None or "multinational_top_up_tax" not in forecast.children
    excess_profit = system.variables[EXCESS]
    assert excess_profit.entity.key == "firm"
    assert excess_profit.hidden_input
    assert excess_profit.default_value == 0
    rate = system.variables[RATE]
    assert rate.entity.key == "firm"
    assert rate.hidden_input and rate.formulas
