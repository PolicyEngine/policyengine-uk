"""``calculate`` needs a variable name, and simulations have no ``calculate_all``.

``Simulation.calculate`` used to default the variable name to ``None`` and
then call ``calculate_all`` without the year that method requires, so a call
without a name always raised a ``TypeError`` about ``year``. A search of
PolicyEngine's repositories found no other caller of ``calculate_all``. Both
are gone, and Python names the missing argument, as it already did for
``Microsimulation.calculate``.
"""

import pytest

from policyengine_uk import Microsimulation, Simulation

SITUATION = {
    "people": {"adult": {"age": {2026: 40}}},
    "benunits": {"benunit": {"members": ["adult"]}},
    "households": {"household": {"members": ["adult"]}},
}


def test_calculate_without_a_variable_name_names_the_missing_argument():
    simulation = Simulation(situation=SITUATION)
    with pytest.raises(TypeError, match="variable_name"):
        simulation.calculate(period=2026)


@pytest.mark.parametrize("simulation_class", [Simulation, Microsimulation])
def test_simulations_have_no_calculate_all(simulation_class):
    assert not hasattr(simulation_class, "calculate_all")
