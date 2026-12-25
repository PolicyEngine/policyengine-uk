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


def test_older_brother():
    sim = home({"age": 72, "state_pension": 300 * 52})
    assert addition(sim)[0] == pytest.approx(150 - 20.40)


def test_working_head():
    sim = home(
        {
            "age": 45,
            "weekly_hours": 35,
            "employment_income": 700 * 52,
            "is_household_head": True,
        }
    )
    assert addition(sim)[0] == pytest.approx(150 - 131.45)


def test_joint_owners_do_not_count_each_other():
    sim = home({"age": 72, "state_pension": 300 * 52}, second_cost=50)
    assert addition(sim) == pytest.approx([150, 50])


def test_commercial_lodger():
    sim = home({"age": 45, "pays_rent_to_householder": True})
    assert addition(sim)[0] == pytest.approx(150)


def test_projected_scale():
    dwp = home({"age": 45}).tax_benefit_system.parameters(2030).gov.dwp
    pc = dwp.pension_credit.guarantee_credit.non_dependant_deduction
    hb = dwp.housing_benefit.non_dep_deduction.amount
    assert pc.amounts == pytest.approx(hb.amounts)
    assert pc.thresholds == pytest.approx(hb.thresholds)


def test_family_awards():
    sim = home(
        {"age": 45, "weekly_hours": 35, "employment_income": 250 * 52},
        {"child": {"age": 6}, "younger": {"age": 4}},
        claim=True,
    )
    # £250 + £192.22 UC + £44.95 Child Benefit exceeds £485.
    assert addition(sim)[0] == pytest.approx(150 - 119.85)


@pytest.mark.parametrize(
    "age, award", [(24, "universal_credit"), (75, "pension_credit")]
)
def test_calculated_exemption(age, award):
    sim = home({"age": age}, claim=True)
    sim.set_input("is_household_head", 2026, [True, False])
    assert sim.calculate(award, 2026)[1] > 0
    assert addition(sim)[0] == pytest.approx(150)


def test_fractional_cost_without_non_dependants():
    sim = home({"age": 45, "pays_rent_to_householder": True})
    sim.set_input("pension_credit_eligible_housing_costs", 2026, [7801, 0])
    assert addition(sim)[0] == pytest.approx(150.02)


def test_fractional_weekly_cost():
    sim = home({"age": 45})
    sim.set_input("pension_credit_eligible_housing_costs", 2026, [7801, 0])
    assert addition(sim)[0] == pytest.approx(150.02 - 20.40)


@pytest.mark.parametrize(
    "name,value,age,hours,expected",
    [
        ("age_threshold", 21, 20, 16, 0),
        ("remunerative_work_hours", 20, 45, 18, 20.40),
        ("income_related_benefit_age_limit", 27, 26, 0, 0),
    ],
)
def test_shared_limits(name, value, age, hours, expected):
    sim = home(
        {
            "age": age,
            "weekly_hours": hours,
            "employment_income": 250 * 52 if hours else 0,
            "universal_credit_reported": 0 if hours else 520,
        }
    )
    limits = sim.tax_benefit_system.parameters.gov.dwp.housing_benefit.non_dep_deduction
    getattr(limits, name).update(period="2026", value=value)
    assert addition(sim)[0] == pytest.approx(150 - expected)
