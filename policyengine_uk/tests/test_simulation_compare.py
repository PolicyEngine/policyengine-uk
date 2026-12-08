"""``Simulation.compare`` and ``Microsimulation.compare`` were removed.

Nothing called them, ``Microsimulation.compare`` failed without a variable
list, and ``change_only`` dropped variables whose values fell. A comparison
frame is built from ``calculate_dataframe`` on each simulation instead.
"""

import pytest

from policyengine_uk import Microsimulation, Simulation


@pytest.mark.parametrize(
    "simulation_class",
    [Simulation, Microsimulation],
    ids=["Simulation", "Microsimulation"],
)
def test_simulations_have_no_compare(simulation_class):
    defined_here = {
        name
        for ancestor in simulation_class.__mro__
        if ancestor.__module__.startswith("policyengine_uk")
        for name in vars(ancestor)
    }
    assert "compare" not in defined_here
