"""Firm tobacco products duty.

``firm_tobacco_duty`` reads the household ``gov.hmrc.tobacco_duty.rates``, so
a reform to one shared rate moves household ``tobacco_duty`` and the firm duty
together. Its inputs default to 0. The cigarette minimum excise tax (MET)
binds below the price per stick at which the specific amount plus 16.5% of
the price reaches it. Rates for 2026-27: specific 35.35p and MET 47.193p a
stick to 1 October 2026 (178 days), then 39.409p and 51.875p (187 days).
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario

YEAR = 2026
INPUTS = (
    "firm_cigarette_sticks",
    "firm_cigarette_retail_value",
    "firm_hand_rolling_tobacco_kg",
    "firm_cigars_kg",
    "firm_other_tobacco_kg",
    "firm_heated_tobacco_kg",
)
# A household smoking 20 cigarettes a week at £20 a pack, and a firm
# releasing the same 1,040 sticks at the same £1 a stick.
HOUSEHOLD = {
    "people": {"person": {"age": {YEAR: 40}}},
    "benunits": {"benunit": {"members": ["person"]}},
    "households": {
        "household": {
            "members": ["person"],
            "cigarettes_per_week": {YEAR: 20},
            "cigarette_price_per_pack": {YEAR: 20},
        }
    },
}
MATCHING_FIRM = {
    "firm_cigarette_sticks": {YEAR: 1_040},
    "firm_cigarette_retail_value": {YEAR: 1_040},
}
SHARED_RATE_CHANGES = {
    "gov.hmrc.tobacco_duty.rates.cigarette_minimum": {str(YEAR): 1},
}
FIRST, SECOND = 178 / 365, 187 / 365


def simulate(firms, household=None, changes=None):
    situation = {**(household or {}), "firms": firms}
    return Simulation(
        situation=situation, scenario=Scenario(parameter_changes=changes or {})
    )


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def test_defaults_give_zero():
    """Firms with other inputs but none of the tobacco ones pay no duty."""
    simulation = simulate(
        {
            "company": {"firm_taxable_trading_profit": {YEAR: 1_000_000}},
            "sole_trader": {"firm_legal_form": {YEAR: "SOLE_TRADER"}},
        }
    )
    assert values(simulation, "firm_tobacco_duty").tolist() == [0, 0]
    for name in INPUTS:
        assert values(simulation, name).tolist() == [0, 0]


def test_zero_inputs_match_unset_inputs():
    zeros = simulate({"firm": {name: {YEAR: 0} for name in INPUTS}})
    assert values(zeros, "firm_tobacco_duty").tolist() == [0]


def test_firm_and_household_duty_agree_on_the_same_cigarettes():
    """1,040 sticks at £1: 1,040 x (0.5185 x 178 + 0.55909 x 187) / 365 = 560.87."""
    simulation = simulate({"firm": MATCHING_FIRM}, HOUSEHOLD)
    firm = values(simulation, "firm_tobacco_duty")
    household = values(simulation, "tobacco_duty")
    assert firm == pytest.approx([560.8672], abs=0.01)
    assert firm == pytest.approx(household, abs=0.01)


def test_a_shared_rate_reform_moves_household_and_firm_duty():
    """A £1 MET per stick binds for both: 1,040 x 1 = 1,040 each."""
    baseline = simulate({"firm": MATCHING_FIRM}, HOUSEHOLD)
    reform = simulate({"firm": MATCHING_FIRM}, HOUSEHOLD, SHARED_RATE_CHANGES)
    for variable in ("firm_tobacco_duty", "tobacco_duty"):
        assert values(reform, variable) == pytest.approx([1_040], abs=0.01)
        assert values(reform, variable) > values(baseline, variable)


def test_a_specific_rate_reform_sets_the_firm_duty_above_the_met():
    """A 50p specific amount all year, at £1 a stick: 100,000 x (0.50 +
    0.165) = 66,500, above the MET in both segments."""
    firm = {
        "firm_cigarette_sticks": {YEAR: 100_000},
        "firm_cigarette_retail_value": {YEAR: 100_000},
    }
    changes = {"gov.hmrc.tobacco_duty.rates.cigarette_specific": {str(YEAR): 0.5}}
    reform = values(simulate({"firm": firm}, changes=changes), "firm_tobacco_duty")
    assert reform == pytest.approx([66_500], abs=0.05)


def test_the_met_binds_below_the_threshold_price():
    """Below about 71.8p a stick (75.6p from 1 October) the MET binds, so the
    duty does not depend on the price; above it, it rises with the price."""
    prices = [0.3, 0.5, 0.7, 0.8, 1.0]
    sticks = 10_000
    simulation = simulate(
        {
            f"firm_{i}": {
                "firm_cigarette_sticks": {YEAR: sticks},
                "firm_cigarette_retail_value": {YEAR: sticks * price},
            }
            for i, price in enumerate(prices)
        }
    )
    duty = values(simulation, "firm_tobacco_duty")
    met = sticks * (0.47193 * FIRST + 0.51875 * SECOND)
    assert duty[:2] == pytest.approx([met, met], abs=0.01)
    # 70p: ad valorem 0.3535 + 0.1155 = 0.469 < 0.47193 and
    # 0.39409 + 0.1155 = 0.50959 < 0.51875, so the MET still binds.
    assert duty[2] == pytest.approx(met, abs=0.01)
    # 80p: 0.3535 + 0.132 = 0.4855 and 0.39409 + 0.132 = 0.52609, both above.
    above = sticks * ((0.3535 + 0.132) * FIRST + (0.39409 + 0.132) * SECOND)
    assert duty[3] == pytest.approx(above, abs=0.01)
    assert duty[4] > duty[3] > met


def test_a_met_reform_moves_only_firms_below_the_threshold():
    firms = {
        "cheap": {
            "firm_cigarette_sticks": {YEAR: 10_000},
            "firm_cigarette_retail_value": {YEAR: 5_000},
        },
        "premium": {
            "firm_cigarette_sticks": {YEAR: 10_000},
            "firm_cigarette_retail_value": {YEAR: 15_000},
        },
    }
    changes = {"gov.hmrc.tobacco_duty.rates.cigarette_minimum": {str(YEAR): 0.5}}
    baseline = values(simulate(firms), "firm_tobacco_duty")
    reform = values(simulate(firms, changes=changes), "firm_tobacco_duty")
    # Cheap: 10,000 x 0.5 = 5,000 in place of the day-weighted MET.
    assert reform[0] == pytest.approx(5_000, abs=0.01)
    assert reform[0] != pytest.approx(baseline[0], abs=0.01)
    assert reform[1] == pytest.approx(baseline[1], abs=0.01)


def test_years_before_the_rate_schedule_are_zero():
    firm = {
        "firm_cigarette_sticks": {2023: 1_040},
        "firm_cigarette_retail_value": {2023: 1_040},
        "firm_cigars_kg": {2023: 10},
    }
    simulation = simulate({"firm": firm})
    assert values(simulation, "firm_tobacco_duty", 2023).tolist() == [0]


def test_receipts_are_outturn_statistics_outside_the_economy():
    from policyengine_uk import CountryTaxBenefitSystem

    parameter = (
        CountryTaxBenefitSystem().parameters.gov.hmrc.tobacco_duty.statistics.receipts
    )
    assert parameter.metadata["economy"] is False
    assert parameter.metadata["reference"]
    assert parameter("2025-01-01") == 7_567_000_000
