"""Compare debt deductions at the household's current circumstances (#3653)."""

import numpy as np
import pytest
from policyengine_core.simulations.current_law_values import export_current_law_values

from policyengine_uk import Simulation
from policyengine_uk.variables.gov.dwp.universal_credit.deductions._reduction_allocation import (
    allocate_uc_reductions,
)

REFORM = {"gov.hmrc.income_tax.rates.uk[1].rate": {"2015-01-01.2100-12-31": 0.46}}
AWARD = "universal_credit_pre_benefit_cap"


def singles(year=2026, regions=("LONDON",), **person):
    case = {"people": {}, "benunits": {}, "households": {}}
    for i, region in enumerate(regions):
        key = str(i)
        case["people"][key] = {name: {year: value} for name, value in person.items()}
        case["benunits"][key] = {
            "members": [key],
            "uc_deduction_random_draw": {year: 0.2},
        }
        case["households"][key] = {"members": [key], "region": {year: region}}
    return case


def test_edited_age_keeps_the_deduction():
    sim = Simulation(situation=singles(age=70), reform=REFORM)
    sim.set_input("age", 2026, [35])
    # SI 2013/376 reg 36: £424.90 x 12. The model takes 15% and
    # other components of net income total -£80 in the unchanged case.
    for name, amount in (
        ("uc_deductions", 764.82),
        ("universal_credit", 4333.98),
        ("household_net_income", 4253.98),
    ):
        assert sim.calculate(name, 2026)[0] == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize("copy", ["original", "clone", "branch"])
@pytest.mark.parametrize("calculated", [False, True])
def test_removing_income_restores_a_current_law_award(copy, calculated):
    sim = Simulation(situation=singles(age=35, employment_income=60000), reform=REFORM)
    if calculated:
        assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(0, abs=0.01)
    if copy == "clone":
        sim = sim.clone()
    elif copy == "branch":
        sim = sim.get_branch("no_pay")
    sim.delete_arrays("employment_income_before_lsr", 2026)
    assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(764.82, abs=0.01)


def test_supplied_nil_award_expires_on_edit():
    case = singles(age=70)
    current = Simulation(situation=case).current_law_simulation()
    sim = Simulation(situation=case, reform=REFORM)
    sim.supply_current_law_values(export_current_law_values(current, 2026))
    sim.set_input("age", 2026, [35])
    assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(764.82, abs=0.01)


@pytest.mark.parametrize("year", range(2015, 2031))
def test_age_edits_with_and_without_an_award(year):
    # Only some households have awards. A tax rate above their incomes
    # cannot have created any of them, even at the age boundaries.
    ages = [24, 25, 26, 65, 66, 67, 68, 70]
    regions = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
    sim = Simulation(
        situation=singles(year, regions * len(ages), age=70), reform=REFORM
    )
    sim.set_input("age", year, np.repeat(ages, len(regions)))
    assert sim.calculate("uc_award_carries_deductions", year).all()


def test_only_a_nil_current_law_award_exempts_a_new_claim():
    case = singles(regions=["LONDON"] * 2, age=35)
    sim = Simulation(situation=case, reform=REFORM)
    current = Simulation(situation=case).current_law_simulation()
    current.set_input(AWARD, 2026, [0, 0.01])
    sim.supply_current_law_values(export_current_law_values(current, 2026))
    assert list(sim.calculate("uc_award_carries_deductions", 2026)) == [False, True]


def test_demand_either_side_of_available_uc():
    # Schedule 6 para 3(1)(a): retain 12 monthly pennies from £100.12.
    deductions, _ = allocate_uc_reductions(
        100.12, 0, np.array([99.99, 100, 100.01]), np.inf, 0.12
    )
    assert deductions == pytest.approx([99.99, 100, 100], abs=0.01)


@pytest.mark.parametrize("calculated", [False, True])
def test_new_pay_makes_the_award_reform_only(calculated):
    # At a zero taper the allowance survives £40,000 pay. At 55%
    # even £10,000 net pay would exhaust the £5,098.80 allowance.
    reform = {
        "gov.dwp.universal_credit.means_test.reduction_rate": {
            "2026-01-01.2100-12-31": 0.0
        }
    }
    sim = Simulation(situation=singles(age=35), reform=reform)
    if calculated:
        assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(
            764.82, abs=0.01
        )
    sim.set_input("employment_income", 2026, [40000])
    assert sim.calculate(AWARD, 2026)[0] == pytest.approx(5098.80, abs=0.01)
    assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(0, abs=0.01)


def test_branch_overrides_age_after_calculation_without_changing_parent():
    sim = Simulation(situation=singles(age=70), reform=REFORM)
    assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(0, abs=0.01)
    branch = sim.get_branch("younger")
    branch.set_input("age", 2026, [35])
    clone = branch.clone()
    branch.set_input("age", 2026, [70])
    assert clone.calculate("uc_deductions", 2026)[0] == pytest.approx(764.82, abs=0.01)
    for original in (branch, sim):
        assert original.calculate("uc_deductions", 2026)[0] == pytest.approx(
            0, abs=0.01
        )
