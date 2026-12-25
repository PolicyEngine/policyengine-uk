import pytest
from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def home(adult, others=None, claim=False, second_cost=0):
    people = {
        "owner": {"age": 70, "state_pension": 200 * 52},
        "adult": adult,
        **(others or {}),
    }
    return Simulation(
        situation={
            "people": {
                name: {k: {2026: v} for k, v in inputs.items()}
                for name, inputs in people.items()
            },
            "benunits": {
                "owner_family": {
                    "members": ["owner"],
                    "claims_all_entitled_benefits": {2026: True},
                    "pension_credit_eligible_housing_costs": {2026: 150 * 52},
                },
                "other_family": {
                    "members": list(people)[1:],
                    "claims_all_entitled_benefits": {2026: claim},
                    "pension_credit_eligible_housing_costs": {2026: second_cost * 52},
                },
            },
            "households": {
                "flat": {
                    "members": list(people),
                    "tenure_type": {2026: "OWNED_OUTRIGHT"},
                }
            },
        }
    )


def addition(sim):
    return sim.calculate("housing_costs_minimum_guarantee_addition", 2026) / 52


def test_maternity_pay_in_joint_income():
    sim = home(
        {"age": 45, "weekly_hours": 35, "employment_income": 250 * 52},
        {"partner": {"age": 40, "statutory_maternity_pay": 194 * 52}},
    )
    # £444 is in the £365 to £485 band.
    assert addition(sim)[0] == pytest.approx(150 - 105.20)
