from pathlib import Path

import pytest
from policyengine_core.parameters.helpers import load_parameter_file

ALLOWANCES = (
    Path(__file__).resolve().parents[1]
    / "parameters/gov/dwp/housing_benefit/allowances"
)


@pytest.mark.parametrize(
    "leaf, previous, uprated",
    [
        ("single/younger", 59.20, 61.05),
        ("single/older", 74.70, 77.00),
        ("lone_parent/younger", 59.20, 61.05),
        ("lone_parent/older", 74.70, 77.00),
        ("couple/younger", 89.45, 92.20),
        ("single/aged", 191.15, 197.10),
        ("lone_parent/aged", 191.15, 197.10),
        ("couple/aged", 286.05, 294.90),
    ],
)
def test_allowances_start_on_the_2022_other_rent_commencement(leaf, previous, uprated):
    """Use the other-rent date in article 1(3)(j) of SI 2022/292."""
    allowance = load_parameter_file(str(ALLOWANCES / f"{leaf}.yaml"), leaf)
    assert allowance("2022-03-31") == previous
    assert allowance("2022-04-01") == uprated
