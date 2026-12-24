import numpy as np

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset
from policyengine_uk.tests.test_year_specific_inputs_uprating import (
    JSA_WEEKS,
    _core_file,
    _two_people,
)


def test_the_loaded_dataset_loads_again(tmp_path):
    base = _two_people(bsp_add_calculated_award=True, **{JSA_WEEKS: [16, 0]})
    later = {
        ("person_id", 2026): [2, 1],
        ("bsp_initial_payment_rate", 2026): np.array([b"HIGHER", b"UNKNOWN"]),
        ("bsp_initial_payment_year", 2026): [2026, 0],
        ("bsp_higher_instalments", 2026): [2, 0],
        ("bsp_instalments_received_before_year", 2026): [0, 0],
        ("bsp_standard_instalments", 2026): [0, 0],
        (JSA_WEEKS, 2026): [0, 10],
    }
    first = Simulation(dataset=_core_file(tmp_path / "a.h5", base, later))
    expected = {
        2025: ([1_472.80, 0], [0, 0]),
        2026: ([955.50, 0], [0, 4_200]),
        2027: ([0, 0], [0, 0]),
    }

    def check(simulation, label):
        for year, (jsa, bsp) in expected.items():
            assert np.allclose(
                simulation.calculate("jsa_contrib", year), jsa, atol=0.01
            ), (label, year)
            assert np.allclose(
                simulation.calculate("bsp_calculated", year), bsp, atol=0.01
            ), (label, year, simulation.calculate("bsp_calculated", year))

    check(first, "first")
    check(Simulation(dataset=first.dataset), "again")
    first.dataset.save(str(tmp_path / "b.h5"))
    check(Simulation(dataset=UKMultiYearDataset(str(tmp_path / "b.h5"))), "saved")
    data = first.dataset.copy()
    data.reset_uprating()
    check(Simulation(dataset=data), "reset")
