"""The ESA regulation 71 cases, run through policyengine_uk.Simulation.

The YAML runner builds its simulations without this package's calculate
override, which decodes enums when a branch's tracer has an empty stack. The
ESA mixed-age limit reads its inputs on such a branch, so these cases also
run here.
"""

from pathlib import Path

import numpy as np
import pytest
import yaml

from policyengine_uk import Simulation

CASES = (
    Path(__file__).parent
    / "policy/baseline/finance/benefit/family/esa_income"
    / "esa_income_non_dependants.yaml"
)


def dated(entities, period):
    return {
        name: {
            key: value if key == "members" else {period: value}
            for key, value in inputs.items()
        }
        for name, inputs in entities.items()
    }


@pytest.mark.parametrize(
    "case", yaml.safe_load(CASES.read_text()), ids=lambda case: case["name"]
)
def test_the_case_holds_in_a_uk_simulation(case):
    period = str(case["period"])
    simulation = Simulation(
        situation={
            group: dated(entities, period) for group, entities in case["input"].items()
        }
    )
    for variable, expected in case["output"].items():
        np.testing.assert_allclose(
            np.asarray(simulation.calculate(variable, period), dtype=float),
            np.asarray(expected, dtype=float),
            atol=case.get("absolute_error_margin", 0.01),
            err_msg=variable,
        )
