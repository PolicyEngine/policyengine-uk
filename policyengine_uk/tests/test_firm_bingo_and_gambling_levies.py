"""Bingo duty and the two gambling levies paid by the firm.

Bingo duty reads the rate household ``bingo_duty`` reads and reaches
``firm_tax`` through ``firm_gambling_duty`` only, never ``firm_only_tax``. The
statutory gambling levy and the horserace betting levy have new inputs of
their own, so a firm that supplies only gambling duty inputs pays neither.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.variables.gov.dcms.gambling_levy.firm_gambling_levy import (
    LEVIABLE_AMOUNTS,
)
from policyengine_uk.variables.gov.hmrc.gambling_duty.firm_general_betting_duty import (
    BASES,
)

YEARS = (2024, 2025, 2026, 2027)
NEW_INPUTS = {
    "firm_bingo_promotion_profits": 0,
    **{name: 0 for name in LEVIABLE_AMOUNTS.values()},
    "firm_british_horserace_betting_profits": 0,
    "firm_horserace_levy_exempt_amount_share": 1,
}
LEVIES = ("firm_gambling_levy", "firm_horserace_betting_levy")
DUTY_INPUTS = (
    *BASES.values(),
    "firm_pool_betting_profits",
    "firm_remote_gaming_profits",
    "firm_machine_games_lower_rate_net_takings",
    "firm_machine_games_standard_rate_net_takings",
    "firm_machine_games_standard_rate_higher_stake_net_takings",
    "firm_machine_games_higher_rate_net_takings",
    "firm_casino_gross_gaming_yield",
    "firm_lottery_ticket_sales",
)


def by_year(value):
    return {year: value for year in YEARS}


@pytest.fixture(scope="module")
def simulation():
    """A household that plays bingo; a bingo promoter and the same firm
    without bingo; and an operator supplying every gambling duty input."""
    company = {"firm_taxable_trading_profit": by_year(1_000_000)}
    return Simulation(
        situation={
            "people": {"person": {"age": by_year(40)}},
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {
                "household": {
                    "members": ["person"],
                    "bingo_net_receipts": by_year(1_000),
                }
            },
            "firms": {
                "promoter": {
                    **company,
                    "firm_bingo_promotion_profits": by_year(500_000),
                },
                "company": company,
                "operator": {name: by_year(1_000_000) for name in DUTY_INPUTS},
            },
        }
    )


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def test_every_new_input_is_a_hidden_firm_input_with_an_inert_default(simulation):
    variables = simulation.tax_benefit_system.variables
    for name, default in NEW_INPUTS.items():
        variable = variables[name]
        assert variable.entity.key == "firm", name
        assert variable.hidden_input, name
        assert not variable.formulas and not variable.adds, name
        assert variable.default_value == default, name


def test_every_gambling_levy_rate_has_one_input(simulation):
    rates = simulation.tax_benefit_system.parameters.gov.dcms.gambling_levy.rate
    assert set(rates.children) == set(LEVIABLE_AMOUNTS)


def test_bingo_duty_is_in_firm_gambling_duty(simulation):
    variables = simulation.tax_benefit_system.variables
    assert "firm_bingo_duty" in variables["firm_gambling_duty"].adds
    for total in ("firm_only_tax", "firm_borne_tax"):
        assert "firm_bingo_duty" not in variables[total].adds, total


@pytest.mark.parametrize("year", YEARS)
def test_bingo_moves_firm_tax_but_not_firm_only_tax(simulation, year):
    # 500,000 x 10%; 360 of 365 days in 2025-26; abolished from 2026-27.
    expected = {2024: 50_000, 2025: 50_000 * 360 / 365, 2026: 0, 2027: 0}[year]
    duty = values(simulation, "firm_bingo_duty", year)
    assert duty[:2] == pytest.approx([expected, 0], abs=0.05)
    promoter, company = values(simulation, "firm_tax", year)[:2]
    assert promoter - company == pytest.approx(expected, abs=0.1)
    only = values(simulation, "firm_only_tax", year)
    assert only[0] == only[1]


@pytest.mark.parametrize("year", YEARS)
def test_a_firm_bingo_input_leaves_household_bingo_duty(simulation, year):
    # 1,000 x 10%, 360 of 365 days in 2025-26, nothing after abolition.
    expected = {2024: 100, 2025: 100 * 360 / 365, 2026: 0, 2027: 0}[year]
    assert values(simulation, "bingo_duty", year) == pytest.approx([expected])


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("levy", LEVIES)
def test_gambling_duty_inputs_give_no_levy(simulation, levy, year):
    assert values(simulation, "firm_gambling_duty", 2026)[2] > 0
    assert values(simulation, levy, year).tolist() == [0, 0, 0]
