import numpy as np

from policyengine_uk import Simulation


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
        data.calculate("healthy_start_entitlement", 2025), [0, 442]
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
