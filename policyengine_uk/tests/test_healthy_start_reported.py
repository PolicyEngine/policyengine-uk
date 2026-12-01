import numpy as np
import pytest
from policyengine_core.simulations.simulation_builder import SimulationBuilder

from policyengine_uk import CountryTaxBenefitSystem, Simulation


def family_with_infant():
    """Build a household eligible for Healthy Start from 2025."""
    return Simulation(
        situation={
            "people": {"parent": {"age": {2025: 35}}, "infant": {"age": {2025: 0}}},
            "benunits": {
                "family": {
                    "members": ["parent", "infant"],
                    "universal_credit": {2025: 8_000, 2026: 8_000},
                }
            },
        }
    )


def input_frame(situation):
    return situation.to_input_dataframe().assign(
        person_id__2025=[1, 2],
        benunit_id__2025=[1, 1],
        household_id__2025=[1, 1],
    )


def test_data_keep_current_and_carried_reports_including_zero():
    situation = family_with_infant()
    situation.set_input("healthy_start_vouchers", 2025, [0, 123])
    situation.set_input("healthy_start_vouchers", 2026, [0, 0])
    data = Simulation(dataset=input_frame(situation))

    np.testing.assert_array_equal(
        data.calculate("healthy_start_vouchers", 2025), [0, 123]
    )
    np.testing.assert_array_equal(
        data.calculate("healthy_start_vouchers", 2026), [0, 0]
    )
    np.testing.assert_array_equal(
        data.calculate("healthy_start_vouchers", 2027), [0, 0]
    )

    earlier_report = Simulation(
        dataset=input_frame(situation).drop(columns="healthy_start_vouchers__2026")
    )
    np.testing.assert_array_equal(
        earlier_report.calculate("healthy_start_vouchers", 2027), [0, 123]
    )


def test_data_without_reports_keep_the_default_even_with_entitlement():
    situation = family_with_infant()
    np.testing.assert_allclose(
        situation.calculate("healthy_start_vouchers", 2025), [442, 0]
    )
    data = Simulation(dataset=input_frame(situation))

    np.testing.assert_allclose(
        data.calculate("healthy_start_entitlement", 2025), [221, 221]
    )
    np.testing.assert_array_equal(
        data.calculate("healthy_start_vouchers", 2025), [0, 0]
    )


def test_pregnancy_weeks_apply_only_in_the_year_supplied():
    sim = Simulation(
        situation={
            "people": {
                "person": {
                    "age": {2025: 17},
                    "healthy_start_pregnancy_weeks": {2025: 20},
                }
            }
        }
    )
    np.testing.assert_array_equal(sim.calculate("healthy_start_eligible", 2025), [True])
    np.testing.assert_array_equal(
        sim.calculate("healthy_start_eligible", 2026), [False]
    )


def two_households_with_reports():
    return {
        "people": {
            "parent_a": {"age": {2026: 35}, "healthy_start_vouchers": {2026: 0}},
            "child_a": {"age": {2026: 2}},
            "parent_b": {"age": {2026: 35}},
            "child_b": {"age": {2026: 2}},
        },
        "benunits": {
            "a": {"members": ["parent_a", "child_a"], "universal_credit": {2026: 1000}},
            "b": {"members": ["parent_b", "child_b"], "universal_credit": {2026: 1000}},
        },
        "households": {
            "a": {"members": ["parent_a", "child_a"], "region": {2026: "LONDON"}},
            "b": {"members": ["parent_b", "child_b"], "region": {2026: "LONDON"}},
        },
    }


@pytest.mark.parametrize("builder", ["uk", "core"])
def test_explicit_zero_only_overrides_the_reported_person(builder):
    situation = two_households_with_reports()
    if builder == "core":
        sim = SimulationBuilder().build_from_dict(CountryTaxBenefitSystem(), situation)
    else:
        sim = Simulation(situation=situation)
    np.testing.assert_allclose(
        sim.calculate("healthy_start_vouchers", 2026), [0, 0, 241.80, 0], atol=0.01
    )


def test_sparse_reports_carry_forward_by_person_in_situations_and_data():
    situation = two_households_with_reports()
    situation["people"]["parent_b"]["healthy_start_vouchers"] = {2027: 75}
    sim = Simulation(situation=situation)
    np.testing.assert_allclose(
        sim.calculate("healthy_start_vouchers", 2026), [0, 0, 241.80, 0], atol=0.01
    )
    np.testing.assert_array_equal(
        sim.calculate("healthy_start_vouchers", 2028), [0, 0, 75, 0]
    )
    np.testing.assert_array_equal(
        sim.calculate("healthy_start_vouchers", 2027), [0, 0, 75, 0]
    )
    branch = sim.get_branch("full_report")
    np.testing.assert_array_equal(
        branch.calculate("healthy_start_vouchers", 2028), [0, 0, 75, 0]
    )
    branch.set_input("healthy_start_vouchers", 2027, [50, 0, 0, 0])
    np.testing.assert_array_equal(
        branch.calculate("healthy_start_vouchers", 2028), [50, 0, 0, 0]
    )
    np.testing.assert_array_equal(
        sim.calculate("healthy_start_vouchers", 2028), [0, 0, 75, 0]
    )
    frame = sim.to_input_dataframe().assign(
        person_id__2026=[1, 2, 3, 4],
        benunit_id__2026=[1, 1, 2, 2],
        household_id__2026=[1, 1, 2, 2],
    )
    data = Simulation(dataset=frame)
    np.testing.assert_array_equal(
        data.calculate("healthy_start_vouchers", 2026), [0, 0, 0, 0]
    )
    np.testing.assert_array_equal(
        data.calculate("healthy_start_vouchers", 2028), [0, 0, 75, 0]
    )
