"""Taking the deferred surcharge out of tax raises net income by that amount.

The deferral's income test can read net income, as the OBR's costing did (2
April 2026, para. 1.13). Net income there is hbai_household_net_income, which
does not deduct the surcharge, so the test does not depend on its own result.
"""

import pytest

from policyengine_uk import Simulation

YEAR = 2028
DEFERRAL = "gov.hmrc.council_tax.high_value_surcharge.deferral"
OBR_COSTING = {
    "income.limit": 30_000,
    "income.sources": ["hbai_household_net_income"],
    "capital.limit": 1_000_000_000_000,
    "require_both_tests": True,
    "disability_route": False,
    "take_up": 0.75,
}


def simulation(earnings, changes):
    return Simulation(
        situation={
            "people": {
                "owner": {"age": {YEAR: 50}, "employment_income": {YEAR: earnings}}
            },
            "benunits": {"benunit": {"members": ["owner"]}},
            "households": {
                "home": {
                    "members": ["owner"],
                    "region": {YEAR: "LONDON"},
                    "tenure_type": {YEAR: "OWNED_OUTRIGHT"},
                    "main_residence_value": {YEAR: 2_300_000},
                    "savings": {YEAR: 100_000},
                    "council_tax": {YEAR: 0},
                }
            },
        },
        reform={
            f"{DEFERRAL}.{name}": {str(YEAR): value} for name, value in changes.items()
        },
    )


def value(sim, variable):
    return float(sim.calculate(variable, YEAR)[0])


def test_the_switch_raises_net_income_by_the_deferred_amount():
    owed = simulation(35_000, {"deduct_from_tax": False})
    paid = simulation(35_000, {"deduct_from_tax": True})
    assert value(owed, "high_value_council_tax_surcharge_deferred") == 2_500
    assert value(paid, "high_value_council_tax_surcharge_deferred") == 2_500
    for variable, change in {
        "household_tax": -2_500,
        "gov_tax": -2_500,
        "household_net_income": 2_500,
        "hbai_household_net_income": 0,
    }.items():
        assert value(paid, variable) - value(owed, variable) == pytest.approx(
            change, abs=0.01
        ), variable


@pytest.mark.parametrize(
    "earnings, deferred",
    [
        # Income tax £4,686 (20% of £23,430) and National Insurance £1,874.40
        # (8% of £23,430) leave £29,439.60, under £30,000.
        (36_000, 1_875),
        # Income tax £5,486 and National Insurance £2,194.40 leave £32,319.60.
        (40_000, 0),
    ],
)
def test_the_obr_costing_assumption_tests_net_income(earnings, deferred):
    sim = simulation(earnings, {**OBR_COSTING, "deduct_from_tax": True})
    assert value(sim, "high_value_council_tax_surcharge_deferred") == deferred
    assert value(sim, "high_value_council_tax_surcharge") == 2_500 - deferred
