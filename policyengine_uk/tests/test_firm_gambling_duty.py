"""Gambling duties paid by the firm as operator.

Five of the six duties tested here read the rates the household gambling
duties read, so a shared rate reform moves both sides and reaches households
through household ``gambling_duty``, not through ``firm_only_tax`` or
``firm_tax_change_total``.
Two things reach no household: the casino bands, which household
``gaming_duty`` does not read, and the machine games floor, which the firm
side applies to the sum over types of machine and the household side to each
type. Every input defaults to 0 (premises to 1), so with none supplied every
duty is 0. Bingo duty, the seventh term of ``firm_gambling_duty``, reads the
household bingo rate and is tested in ``test_firm_bingo_and_gambling_levies.py``.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.variables.gov.hmrc.gambling_duty.firm_general_betting_duty import (
    BASES,
)

YEAR = 2027
YEARS = (2024, 2025, 2026, 2027)
ALWAYS = "2015-01-01.2035-12-31"
DUTIES = (
    "firm_general_betting_duty",
    "firm_pool_betting_duty",
    "firm_remote_gaming_duty",
    "firm_machine_games_duty",
    "firm_gaming_duty",
    "firm_lottery_duty",
)
MONEY_INPUTS = (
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

# The same distinct amounts on the household side and the firm side.
HOUSEHOLD_AMOUNTS = {
    "land_based_fixed_odds_betting_net_losses": 1_000,
    "remote_uk_horseracing_betting_net_losses": 2_000,
    "horse_and_dog_pool_betting_net_losses": 4_000,
    "remote_other_betting_net_losses": 11_000,
    "financial_spread_betting_net_losses": 13_000,
    "other_spread_betting_net_losses": 17_000,
    "betting_exchange_commission": 19_000,
    "pool_betting_net_receipts": 23_000,
    "remote_gaming_net_losses": 29_000,
    "machine_games_lower_rate_net_takings": 31_000,
    "machine_games_standard_rate_net_takings": 37_000,
    "machine_games_standard_rate_higher_stake_net_takings": 12_000,
    "machine_games_higher_rate_net_takings": 41_000,
    "national_lottery_ticket_spending": 43_000,
}
FIRM_AMOUNTS = {
    "firm_fixed_odds_betting_profits": 7_000,
    "firm_remote_betting_profits": 11_000,
    "firm_financial_spread_betting_profits": 13_000,
    "firm_other_spread_betting_profits": 17_000,
    "firm_betting_exchange_commission": 19_000,
    "firm_pool_betting_profits": 23_000,
    "firm_remote_gaming_profits": 29_000,
    "firm_machine_games_lower_rate_net_takings": 31_000,
    "firm_machine_games_standard_rate_net_takings": 37_000,
    "firm_machine_games_standard_rate_higher_stake_net_takings": 12_000,
    "firm_machine_games_higher_rate_net_takings": 41_000,
    "firm_lottery_ticket_sales": 43_000,
}
# Duties whose base and rule are the same on both sides for amounts of 0 or
# more. Gaming duty is not: the household side uses an average rate.
SHARED_DUTIES = {
    "firm_general_betting_duty": "general_betting_duty",
    "firm_pool_betting_duty": "pool_betting_duty",
    "firm_remote_gaming_duty": "remote_gaming_duty",
    "firm_machine_games_duty": "machine_games_duty",
    "firm_lottery_duty": "lottery_duty",
}


def by_year(amounts):
    return {name: {year: value for year in YEARS} for name, value in amounts.items()}


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


@pytest.fixture(scope="module")
def household_and_firms():
    return Simulation(
        situation={
            "people": {"person": {"age": {year: 40 for year in YEARS}}},
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {
                "household": {"members": ["person"], **by_year(HOUSEHOLD_AMOUNTS)}
            },
            "firms": {
                "operator": by_year(FIRM_AMOUNTS),
                "company": {"firm_taxable_trading_profit": {YEAR: 1_000_000}},
                "sole_trader": {"firm_legal_form": {YEAR: "SOLE_TRADER"}},
            },
        }
    )


# Inputs


def test_every_input_is_a_hidden_firm_input(household_and_firms):
    variables = household_and_firms.tax_benefit_system.variables
    assert len(MONEY_INPUTS) == 13
    for name in (*MONEY_INPUTS, "firm_casino_premises"):
        variable = variables[name]
        assert variable.entity.key == "firm", name
        assert variable.hidden_input, name
        assert not variable.formulas and not variable.adds, name
        assert variable.default_value == (name == "firm_casino_premises"), name


@pytest.mark.parametrize("duty", (*DUTIES, "firm_gambling_duty"))
def test_firms_without_gambling_inputs_pay_no_duty(household_and_firms, duty):
    assert values(household_and_firms, duty)[1:].tolist() == [0, 0]


# Against the household duties


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("duty", SHARED_DUTIES)
def test_the_same_amounts_give_the_household_duty(household_and_firms, duty, year):
    firm = values(household_and_firms, duty, year)[0]
    household = values(household_and_firms, SHARED_DUTIES[duty], year)[0]
    assert household > 0
    assert firm == pytest.approx(household, rel=1e-6)


def test_every_general_betting_rate_has_one_input(household_and_firms):
    parameters = household_and_firms.tax_benefit_system.parameters
    rates = parameters.gov.hmrc.gambling_duty.general_betting.rates
    assert set(rates.children) == set(BASES)


def test_the_machine_games_floor_differs_from_the_household_rule():
    """A loss of £1,000 at 5% beside takings of £1,000 at 20%: the Act sums
    before the floor (£150); the household rule floors each type (£200)."""
    simulation = Simulation(
        situation={
            "people": {"person": {"age": {YEAR: 40}}},
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {
                "household": {
                    "members": ["person"],
                    "machine_games_lower_rate_net_takings": {YEAR: -1_000},
                    "machine_games_standard_rate_net_takings": {YEAR: 1_000},
                }
            },
            "firms": {
                "arcade": {
                    "firm_machine_games_lower_rate_net_takings": {YEAR: -1_000},
                    "firm_machine_games_standard_rate_net_takings": {YEAR: 1_000},
                }
            },
        }
    )
    assert values(simulation, "firm_machine_games_duty") == pytest.approx([150])
    assert values(simulation, "machine_games_duty") == pytest.approx([200])


# Reforms, with a dataset

REMOTE_GAMING_REFORM = {"gov.hmrc.gambling_duty.remote_gaming.rate": {ALWAYS: 0.5}}
BANDS_REFORM = {
    "gov.hmrc.gambling_duty.gaming.normal_six_month_bands[0].rate": {ALWAYS: 0.25}
}
CONSUMER_LUMP_SUM = {
    "gov.contrib.policyengine.budget.consumer_incident_tax_change": {ALWAYS: 1},
    "gov.contrib.policyengine.firm_incidence.capital": {ALWAYS: 0.5},
    "gov.contrib.policyengine.firm_incidence.consumer": {ALWAYS: 0.5},
}
HOUSEHOLD_VARIABLES = (
    "gaming_duty",
    "gambling_duty",
    "gov_tax",
    "household_tax",
    "household_net_income",
    "firm_tax_change_total",
)


def dataset() -> UKSingleYearDataset:
    """Two households that gamble online and in casinos, an online operator
    and a casino."""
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
                "remote_gaming_net_losses": [1_000.0, 2_000.0],
                "land_based_casino_net_losses": [1_000.0, 0.0],
            }
        ),
        firm=pd.DataFrame(
            {
                "firm_id": [1, 2],
                "firm_weight": [5.0, 3.0],
                "firm_remote_gaming_profits": [1_000_000.0, 0.0],
                "firm_casino_gross_gaming_yield": [0.0, 1_000_000.0],
            }
        ),
        fiscal_year=YEAR,
    )


def reformed(reform):
    return Microsimulation(dataset=dataset(), reform=reform)


@pytest.fixture(scope="module")
def remote_gaming_reform():
    return reformed(REMOTE_GAMING_REFORM)


@pytest.fixture(scope="module")
def bands_reform():
    return reformed(BANDS_REFORM)


def change(simulation, variable):
    return values(simulation, variable) - values(simulation.baseline, variable)


def test_a_shared_rate_reform_moves_the_firm_and_household_duties(
    remote_gaming_reform,
):
    # 40% to 50%: 1,000,000 x 10 points; 1,000 and 2,000 x 10 points.
    assert change(remote_gaming_reform, "firm_gambling_duty") == pytest.approx(
        [100_000, 0], abs=0.05
    )
    assert change(remote_gaming_reform, "gambling_duty") == pytest.approx(
        [100, 200], abs=0.01
    )


def test_a_bands_reform_moves_the_firm_duty_and_no_household_variable(bands_reform):
    # £500,000 in each half-year, all in the first band: 1,000,000 x 10 points.
    assert change(bands_reform, "firm_gambling_duty") == pytest.approx(
        [0, 100_000], abs=0.05
    )
    for variable in HOUSEHOLD_VARIABLES:
        assert change(bands_reform, variable).tolist() == [0, 0], variable


@pytest.mark.parametrize("reform", ("remote_gaming_reform", "bands_reform"))
def test_a_reform_leaves_firm_only_tax_and_the_change_total(reform, request):
    simulation = request.getfixturevalue(reform)
    for variable in ("firm_only_tax", "firm_borne_tax", "firm_tax_change_total"):
        assert change(simulation, variable).tolist() == [0, 0], variable


@pytest.mark.parametrize(
    "reform", (REMOTE_GAMING_REFORM, BANDS_REFORM), ids=("shared rate", "bands")
)
def test_a_reform_with_the_consumer_lump_sum_does_not_raise(reform):
    simulation = reformed({**reform, **CONSUMER_LUMP_SUM})
    simulation.calculate("firm_tax_incidence", YEAR)


# Tracing


def test_a_traced_simulation_gives_the_same_duties(household_and_firms):
    traced = Simulation(
        situation={"firms": {"operator": by_year(FIRM_AMOUNTS)}}, trace=True
    )
    for duty in SHARED_DUTIES:
        assert (
            values(traced, duty, 2026)[0] == values(household_and_firms, duty, 2026)[0]
        ), duty


class NeutraliseGamblingDuties(Reform):
    def apply(self):
        for variable in (*DUTIES, "firm_gambling_duty"):
            self.neutralize_variable(variable)


def test_gambling_duty_is_in_firm_tax_only(remote_gaming_reform):
    variables = remote_gaming_reform.tax_benefit_system.variables
    assert "firm_gambling_duty" in variables["firm_tax"].adds
    assert not set(DUTIES) & set(variables["firm_tax"].adds)
    for total in ("firm_only_tax", "firm_borne_tax"):
        assert not {*DUTIES, "firm_gambling_duty"} & set(variables[total].adds)


@pytest.mark.parametrize("reform", ("remote_gaming_reform", "bands_reform"))
def test_a_reform_moves_firm_tax_by_the_change_in_the_duty(reform, request):
    simulation = request.getfixturevalue(reform)
    expected = change(simulation, "firm_gambling_duty")
    assert (expected > 0).any()
    assert change(simulation, "firm_tax") == pytest.approx(expected, abs=0.1)


def test_totals_match_a_system_without_the_duties_when_inputs_are_unset():
    firms = {
        "company": {"firm_taxable_trading_profit": {YEAR: 1_000_000}},
        "sole_trader": {"firm_legal_form": {YEAR: "SOLE_TRADER"}},
    }
    with_duties = Simulation(situation={"firms": firms})
    without = Simulation(situation={"firms": firms}, reform=NeutraliseGamblingDuties)
    for total in ("firm_tax", "firm_only_tax", "firm_borne_tax"):
        assert np.array_equal(values(with_duties, total), values(without, total))
