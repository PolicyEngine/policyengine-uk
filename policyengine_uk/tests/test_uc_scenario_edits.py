"""Household edits alongside scenario and labour supply changes."""

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation
from policyengine_uk.scenarios import reform_pip_phase_in
from policyengine_uk.tests.test_uc_debt_deductions_after_an_edit import (
    REFORM,
    singles,
    uc_reform,
    weighted_singles,
)
from policyengine_uk.utils.current_law import current_law_at_inputs

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def test_pay_cut_in_another_home():
    scenario = Scenario(
        parameter_changes={"gov.dwp.universal_credit.means_test.reduction_rate": 0.40},
        simulation_modifier=lambda sim: sim.set_input(
            "employment_income", 2026, [8370, 8370]
        ),
    )
    sim = Simulation(
        situation=singles(regions=["LONDON"] * 2, age=35, employment_income=9300),
        scenario=scenario,
    )
    sim.set_input("employment_income", 2026, [9000, 8370])
    # Regs 22 and 36. Only £9,000 qualifies at 55%. At 40% the second
    # award is £424.90 x 12 - £8,370 x 40%, with no debt.
    assert sim.calculate("uc_deductions", 2026) == pytest.approx(
        [764.8200, 0.0000], abs=0.001
    )
    assert sim.calculate("universal_credit", 2026)[1] == pytest.approx(
        1750.8000, abs=0.001
    )


def test_health_element_added_by_a_modifier():
    case = singles(
        regions=["LONDON"] * 2,
        age=35,
        private_pension_income=11000,
        uc_limited_capability_for_WRA=True,
    )
    for family in case["benunits"].values():
        family["uc_receives_new_claimant_health_element"] = {2026: False}
    scenario = Scenario(
        simulation_modifier=lambda sim: sim.set_input(
            "uc_LCWRA_element", 2026, [7200, 7200]
        )
    )
    sim = Simulation(situation=case, scenario=scenario)
    sim.set_input("uc_LCWRA_element", 2026, [0, 7200])
    # (£424.90 + £429.80) x 12 falls short of £11,000.
    # (£424.90 + £600) x 12 - £11,000 is a reform-only award.
    assert sim.calculate("universal_credit", 2026)[1] == pytest.approx(
        1298.8000, abs=0.001
    )


def test_category_stored_by_a_modifier():
    council, owned = "RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"
    scenario = Scenario(
        simulation_modifier=lambda sim: sim.set_input(
            "tenure_type", 2026, np.array([council, council])
        )
    )
    sim = Simulation(
        situation=singles(regions=["LONDON"] * 2, age=35), scenario=scenario
    )
    sim.set_input("tenure_type", 2026, np.array([owned, council]))
    with current_law_at_inputs(sim, sim.current_law_simulation()) as current:
        # Current law has no entry for the second home: the model's default.
        assert list(current.calculate("tenure_type", 2026)) == [
            owned,
            "RENT_PRIVATELY",
        ]
    # Reg 36: £424.90 x 12, less 15% for debts.
    assert sim.calculate("universal_credit", 2026) == pytest.approx(
        [4333.9800, 4333.9800], abs=0.001
    )


def pay_scenario(pay):
    return Scenario(
        parameter_changes={"gov.dwp.universal_credit.means_test.reduction_rate": 0.40},
        simulation_modifier=lambda sim: sim.set_input("employment_income", 2026, pay),
    )


def test_underlying_pay_edited_beside_unchanged_scenario_pay():
    case = singles(
        regions=["LONDON"] * 2,
        age=35,
        employment_income=8400,
        private_pension_income=1200,
    )
    sim = Simulation(situation=case, scenario=pay_scenario([7200, 7200]))
    sim.set_input("employment_income_before_lsr", 2026, [8400, 6000])
    sim.set_input("employment_income", 2026, [9000, 7200])
    # Regs 22 and 36 at £6,000: £5,098.80 - £1,200 - £3,300 = £598.80, so the
    # debt of 15% stays. At 40% of £7,200 the award before it is £1,018.80.
    assert sim.calculate("uc_deductions", 2026)[1] == pytest.approx(764.8200, abs=0.001)
    assert sim.calculate("universal_credit", 2026)[1] == pytest.approx(
        253.9800, abs=0.001
    )


def test_one_partners_underlying_pay_edited():
    case = singles(regions=["LONDON"] * 2, age=35)
    for person, pay in (("0", 6000), ("1", 8000)):
        case["people"][person]["employment_income"] = {2026: pay}
    case["benunits"] = {
        "0": {
            "members": ["0", "1"],
            "is_married": {2026: True},
            "uc_deduction_random_draw": {2026: 0.2},
            "uc_latent_deduction_rate": {2026: 0.10},
        }
    }
    case["households"] = {"0": {"members": ["0", "1"], "region": {2026: "LONDON"}}}
    sim = Simulation(situation=case, scenario=pay_scenario([5000, 7000]))
    sim.set_input("employment_income_before_lsr", 2026, [8000, 5000])
    sim.set_input("employment_income", 2026, [8000, 7000])
    # Regs 22 and 36: £666.97 x 12 - 55% x (£8,000 + £5,000) = £853.64 at
    # current law. The scenario pays £8,003.64 - 40% x £15,000, less 10%.
    assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(800.3640, abs=0.001)
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        1203.2760, abs=0.001
    )


def test_stored_values_calculated_from_each_other():
    def store(sim):
        sim.set_input("employment_income", 2026, [18000, 18000])
        sim.set_input("national_insurance", 2026, [0, 0])

    sim = Simulation(
        situation=singles(regions=["LONDON"] * 2, age=35, employment_income=20000),
        scenario=Scenario(simulation_modifier=store),
    )
    sim.set_input("employment_income", 2026, [15000, 18000])
    sim.set_input("national_insurance", 2026, [0, 5])
    with current_law_at_inputs(sim, sim.current_law_simulation()) as current:
        # SSCBA 1992 s. 8: 8% of £15,000 above the model's weekly £241.73 x 52.
        assert current.calculate("national_insurance", 2026) == pytest.approx(
            [194.4032, 5.0000], abs=0.001
        )
        assert current.calculate("employment_income", 2026).tolist() == [15000, 20000]


@pytest.mark.parametrize("first", [None, 0])
def test_health_element_written_back_at_the_reforms_amount(first):
    case = singles(
        regions=["LONDON"] * 2,
        age=35,
        private_pension_income=11000,
        uc_limited_capability_for_WRA=True,
    )
    for family in case["benunits"].values():
        family["uc_receives_new_claimant_health_element"] = {2026: False}
    sim = Simulation(
        situation=case,
        reform=uc_reform("rebalancing.protected_health_element", 600),
    )
    element = np.array(sim.calculate("uc_LCWRA_element", 2026))
    assert element.tolist() == [7200, 7200]
    if first is not None:
        element[0] = first
    sim.set_input("uc_LCWRA_element", 2026, element)
    # Reg 36: (£424.90 + £429.80) x 12 falls short of £11,000, so only the
    # reform pays (£424.90 + £600) x 12 - £11,000 and no debt comes out.
    assert sim.calculate("uc_deductions", 2026).tolist() == [0, 0]
    assert sim.calculate("universal_credit", 2026)[1] == pytest.approx(
        1298.8000, abs=0.001
    )


@pytest.mark.parametrize(
    "year,pension,award", [(2024, 9800, 1194.2800), (2025, 9900, 1179.2400)]
)
def test_health_element_written_back_before_its_2026_amounts(year, pension, award):
    sim = Simulation(
        situation=singles(
            year,
            age=35,
            private_pension_income=pension,
            uc_limited_capability_for_WRA=True,
        ),
        reform={
            "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": {
                "2024-01-01.2100-12-31": 500
            }
        },
    )
    sim.set_input("uc_LCWRA_element", year, sim.calculate("uc_LCWRA_element", year))
    # Reg 36. 2024-25: (£393.45 + £416.19) x 12 falls short of £9,800, and
    # (£500 + £416.19) x 12 doesn't. 2025-26: £400.14, £423.27 and £9,900.
    assert sim.calculate("uc_deductions", year)[0] == pytest.approx(0, abs=0.001)
    assert sim.calculate("universal_credit", year)[0] == pytest.approx(award, abs=0.001)


@pytest.mark.parametrize("element_first", [False, True])
@pytest.mark.parametrize("element_stored", [False, True])
def test_unchanged_maximum_beside_an_edited_health_element(
    element_first, element_stored
):
    case = singles(
        regions=["LONDON"] * 2,
        age=35,
        private_pension_income=11000,
        uc_limited_capability_for_WRA=True,
    )
    for family in case["benunits"].values():
        family["uc_receives_new_claimant_health_element"] = {2026: False}

    def store(sim):
        sim.set_input("uc_maximum_amount", 2026, [12298.80, 12298.80])
        if element_stored:
            sim.set_input("uc_LCWRA_element", 2026, [6000, 7200])

    edits = [
        ("uc_LCWRA_element", [7200, 7200]),
        ("uc_maximum_amount", [12000, 12298.80]),
    ]
    sim = Simulation(situation=case, scenario=Scenario(simulation_modifier=store))
    for name, values in edits if element_first else edits[::-1]:
        sim.set_input(name, 2026, values)
    with current_law_at_inputs(sim, sim.current_law_simulation()) as current:
        # Reg 36: (£424.90 + £429.80) x 12 for the family nobody edited.
        assert current.calculate("uc_maximum_amount", 2026) == pytest.approx(
            [12000.0000, 10256.4000], abs=0.001
        )
    # That falls short of £11,000. £12,298.80 - £11,000 is a reform-only award.
    assert sim.calculate("uc_deductions", 2026)[1] == pytest.approx(0, abs=0.001)
    assert sim.calculate("universal_credit", 2026)[1] == pytest.approx(
        1298.8000, abs=0.001
    )


def test_pip_phase_in_preserves_the_other_persons_components():
    case = singles(regions=["LONDON"] * 2, age=35, pip_dl=1000, pip_phase_in_draw=0)
    sim = Simulation(situation=case, scenario=reform_pip_phase_in)
    assert sim.calculate("pip", 2026).tolist() == [0, 0]
    sim.set_input("pip", 2026, [500, 0])
    with current_law_at_inputs(sim, sim.current_law_simulation()) as current:
        # The second person's £1,000 daily living component still counts.
        assert current.calculate("pip", 2026).tolist() == [500, 1000]


def test_pay_edit_before_dynamics():
    sim = weighted_singles(
        1, REFORM, employment_income=60000, hours_worked=1820, is_male=True
    )
    sim.set_input("employment_income_before_lsr", 2026, [0])
    for after in (False, True):
        if after:
            sim.apply_dynamics(2026)
        # No earnings. Deduct 15% of £424.90 x 12 under both systems.
        assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(
            764.8200, abs=0.001
        )
        assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
            4333.9800, abs=0.001
        )


def test_subsample_releases_unselected_entries():
    sim = weighted_singles(3, REFORM, employment_income=9300)
    sim.subsample(n=1, time_period=2026, seed=3653)
    assert all(len(values) == 1 for values in sim._built_inputs.built.values())


def test_explicit_pay_array_replaces_both_responses():
    sim = weighted_singles(
        2,
        uc_reform("means_test.reduction_rate", 0.40),
        employment_income=9300,
        hours_worked=1820,
        is_male=True,
    )
    sim.apply_dynamics(2026)
    assert np.asarray(sim.calculate("uc_deductions", 2026)).tolist() == [0, 0]
    pay = np.array(sim.calculate("employment_income", 2026))
    assert pay[1] * 0.55 < 5098.8000
    pay[0] = 8672
    sim.set_input("employment_income", 2026, pay)
    # Both entered wages leave an award at 55%. Debt is 15% of £5,098.80.
    assert np.asarray(sim.calculate("uc_deductions", 2026)) == pytest.approx(
        [764.8200, 764.8200], abs=0.001
    )


def test_first_award_on_a_pay_step_after_a_response():
    elasticity = "gov.simulation.labour_supply_responses.substitution_elasticity"
    reform = {
        **uc_reform("means_test.reduction_rate", 0.40),
        elasticity: {"2026": 0.1},
    }
    sim = Simulation(
        situation=singles(age=35, employment_income=10608, care_hours=35, iidb=1300),
        reform=reform,
    )
    pay = float(sim.calculate("employment_income", 2026)[0])
    # Regs 22, 30, 36 and 66. The step ends Carer's Allowance, leaving
    # (£424.90 + £209.34) x 12 less IIDB and the taper. Current law pays
    # too, so the reform collects 15% of the standard allowance.
    assert pay < 204 * 52 < pay + 1000
    assert 7610.8800 - 1300 - 0.55 * (pay + 1000) > 0
    uc = 7610.8800 - 1300 - 0.40 * (pay + 1000) - 764.8200
    tax_saved = (pay + 4495.4000 - 12570) * 0.20
    # Benefits and each net income are stored as float32. The common
    # £80 household charge cancels in the difference.
    before = np.float32(pay + np.float32(1300 + 4495.4000)) - np.float32(tax_saved)
    after = np.float32(pay + 1000 + np.float32(1300 + uc))
    assert sim.calculate("marginal_tax_rate", 2026)[0] == pytest.approx(
        1 - (after - before) / 1000, abs=0.000001
    )


def test_release_drops_comparison_arrays():
    from policyengine_uk.utils.household_subset import release_branch
    from policyengine_uk.utils.measurement_branches import hold_deduction_status

    sim = Simulation(situation=singles(age=35), reform=REFORM)
    branch = sim.get_branch("step")
    hold_deduction_status(sim, branch, 2026)
    release_branch(branch)
    assert not hasattr(branch, "_built_inputs")
    assert not hasattr(branch, "_held_deductions")
    assert sim._built_inputs.built
