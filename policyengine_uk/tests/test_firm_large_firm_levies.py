"""Gate for the bank levy, the electricity generator levy, landfill tax and the
aggregates levy (#3055).

Each is a rate times a supplied base and is a term of firm_tax and
firm_only_tax. Every new input defaults to 0 (or an allowance share of 1),
so with the inputs unset nothing may move: not firm_tax, not firm_only_tax
and not the weighted change behind firm_tax_change_total, even under a
reform to the new rates. A reform to one rate moves only its own tax.
"""

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
LEVIES = (
    "bank_levy",
    "electricity_generator_levy",
    "landfill_tax",
    "aggregates_levy",
)
TOTALS = ("firm_tax", "firm_only_tax")

# One reform per rate parameter, and the tax it should move.
RATE_REFORMS = {
    "gov.hmrc.bank_levy.rate.short_term": (0.002, "bank_levy"),
    "gov.hmrc.bank_levy.rate.long_term": (0.001, "bank_levy"),
    "gov.hmrc.electricity_generator_levy.rate": (0.7, "electricity_generator_levy"),
    "gov.hmrc.landfill_tax.rate.standard": (200, "landfill_tax"),
    "gov.hmrc.landfill_tax.rate.lower": (20, "landfill_tax"),
    "gov.hmrc.aggregates_levy.rate": (3, "aggregates_levy"),
}
ALL_RATES_REFORM = {path: {ALWAYS: value} for path, (value, _) in RATE_REFORMS.items()}

# Firms that pay other firm taxes but supply none of the new inputs: a bank
# (so bank_levy's defined_for is met), a company and a sole trader.
FIRMS_WITHOUT_INPUTS = {
    "bank": {
        "firm_is_bank": {YEAR: True},
        "firm_taxable_trading_profit": {YEAR: 200_000_000},
        "firm_paybill": {YEAR: 5_000_000},
        "firm_employees": {YEAR: 50},
    },
    "company": {
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 10},
        "firm_standard_rated_supplies": {YEAR: 2_000_000},
    },
    "sole_trader": {
        "firm_legal_form": {YEAR: "SOLE_TRADER"},
        "firm_taxable_trading_profit": {YEAR: 60_000},
    },
}

# Firms that each supply one levy's base.
FIRMS_WITH_INPUTS = {
    "bank": {
        "firm_is_bank": {YEAR: True},
        "firm_bank_levy_short_term_liabilities": {YEAR: 32_000_000_000},
        "firm_bank_levy_long_term_liabilities": {YEAR: 8_000_000_000},
    },
    "generator": {"firm_egl_receipts_before_allowance": {YEAR: 110_000_000}},
    "landfill_operator": {
        "firm_landfill_tonnes_standard_rate": {YEAR: 1_000},
        "firm_landfill_tonnes_lower_rate": {YEAR: 100},
    },
    "quarry": {"firm_aggregates_levy_tonnes": {YEAR: 1_000}},
}


class NeutraliseLevies(Reform):
    def apply(self):
        for variable in LEVIES:
            self.neutralize_variable(variable)


def values(simulation, variable):
    return np.asarray(simulation.calculate(variable, YEAR), dtype=float)


# With the inputs unset


@pytest.fixture(scope="module")
def unset():
    return Simulation(situation={"firms": FIRMS_WITHOUT_INPUTS})


@pytest.fixture(scope="module")
def unset_rate_reform():
    return Simulation(
        situation={"firms": FIRMS_WITHOUT_INPUTS}, reform=ALL_RATES_REFORM
    )


@pytest.mark.parametrize("variable", LEVIES)
def test_levies_are_zero_with_inputs_unset(unset, variable):
    assert values(unset, variable).tolist() == [0, 0, 0]


@pytest.mark.parametrize("variable", TOTALS)
def test_totals_match_a_system_without_the_levies(unset, variable):
    without = Simulation(
        situation={"firms": FIRMS_WITHOUT_INPUTS}, reform=NeutraliseLevies
    )
    assert values(unset, variable).sum() > 0
    assert np.array_equal(values(unset, variable), values(without, variable))


def test_borne_tax_is_zero_with_inputs_unset(unset):
    assert values(unset, "firm_borne_tax").tolist() == [0, 0, 0]


@pytest.mark.parametrize("variable", TOTALS)
def test_rate_reform_leaves_totals_unchanged_with_inputs_unset(
    unset_rate_reform, variable
):
    assert np.array_equal(
        values(unset_rate_reform, variable),
        values(unset_rate_reform.baseline, variable),
    )


def test_rate_reform_leaves_weighted_change_at_zero_with_inputs_unset(
    unset_rate_reform,
):
    """firm_tax_change_total is 0 in any situation, so call its helper."""
    firms = _firms(unset_rate_reform)
    assert firms is not None and firms.count == len(FIRMS_WITHOUT_INPUTS)
    for variable in ("firm_only_tax", *LEVIES):
        change = _weighted_change(
            firms, _firms(unset_rate_reform.baseline), variable, YEAR
        )
        assert change == 0, variable


# A reform to each rate, with every base supplied


@pytest.fixture(scope="module")
def baseline_with_inputs():
    return Simulation(situation={"firms": FIRMS_WITH_INPUTS})


def test_every_levy_is_paid_in_the_baseline(baseline_with_inputs):
    # Bank levy 18m (bank_levy.yaml case 3); EGL (91 x 45% + 274 x 55%) /
    # 365 x 100m; landfill 1,000 x 130.75 + 100 x 8.65; aggregates
    # 1,000 x 2.16.
    expected = {
        "bank_levy": [18_000_000, 0, 0, 0],
        "electricity_generator_levy": [
            0,
            (91 * 0.45 + 274 * 0.55) / 365 * 100_000_000,
            0,
            0,
        ],
        "landfill_tax": [0, 0, 131_615, 0],
        "aggregates_levy": [0, 0, 0, 2_160],
    }
    for variable, amounts in expected.items():
        assert values(baseline_with_inputs, variable) == pytest.approx(
            amounts, rel=1e-6
        ), variable
    assert values(baseline_with_inputs, "firm_only_tax") == pytest.approx(
        np.sum([amounts for amounts in expected.values()], axis=0), rel=1e-6
    )


@pytest.mark.parametrize("path", sorted(RATE_REFORMS))
def test_a_rate_reform_moves_only_its_own_tax(path):
    value, target = RATE_REFORMS[path]
    simulation = Simulation(
        situation={"firms": FIRMS_WITH_INPUTS}, reform={path: {ALWAYS: value}}
    )
    baseline = simulation.baseline
    changes = {
        variable: values(simulation, variable) - values(baseline, variable)
        for variable in LEVIES
    }
    assert (changes[target] > 0).any(), target
    for variable, change in changes.items():
        if variable != target:
            assert not change.any(), variable
    for total in TOTALS:
        assert values(simulation, total) - values(baseline, total) == (
            pytest.approx(changes[target], rel=1e-5)
        )
    firms = _firms(simulation)
    weighted = _weighted_change(firms, _firms(baseline), "firm_only_tax", YEAR)
    assert weighted == pytest.approx(changes[target].sum(), rel=1e-5)


# Parameters


def test_egl_rate_is_blended_from_1_april():
    parameter = (
        CountryTaxBenefitSystem().parameters.gov.hmrc.electricity_generator_levy.rate
    )
    assert parameter.metadata["fiscal_year_start"] == "04-01"
    # 1 April to 30 June 2026 is 91 days at 45%; 1 July 2026 to 31 March
    # 2027 is 274 at 55%: 52.51%.
    assert parameter("2026-01-01") == pytest.approx(
        (91 * 0.45 + 274 * 0.55) / 365, rel=1e-6
    )
    assert round(parameter("2026-01-01"), 4) == 0.5251
    assert parameter("2025-01-01") == pytest.approx(0.45)
    assert parameter("2027-01-01") == pytest.approx(0.55)
    assert parameter("2028-01-01") == 0


@pytest.mark.parametrize(
    "path, year, amount",
    [
        ("gov.hmrc.bank_levy.statistics.receipts", 2025, 1_400_000_000),
        ("gov.hmrc.electricity_generator_levy.statistics.receipts", 2025, 41_000_000),
        ("gov.hmrc.landfill_tax.statistics.receipts", 2024, 486_000_000),
        ("gov.hmrc.aggregates_levy.statistics.receipts", 2024, 359_000_000),
    ],
)
def test_receipts_are_outturn_statistics_outside_the_economy(path, year, amount):
    parameter = CountryTaxBenefitSystem().parameters.get_child(path)
    assert parameter.metadata["economy"] is False
    assert parameter.metadata["reference"]
    assert parameter(f"{year}-01-01") == amount
