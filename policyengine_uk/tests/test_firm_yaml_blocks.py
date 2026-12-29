"""YAML policy tests may give firms through a ``firms:`` block.

The YAML test runner builds each case with policyengine-core's
``SimulationBuilder.build_from_dict``. Firm is a core root entity, so the
builder reads a ``firms:`` block beside people or alone, and a firm that
gives ``null`` for a variable leaves it to the variable's formula.
"""

import numpy as np
import pytest
import yaml
from policyengine_core.simulations import SimulationBuilder
from policyengine_core.tools.test_runner import run_tests

from policyengine_uk import CountryTaxBenefitSystem

YEAR = 2026
FIRMS = {"acme": {"firm_paybill": 1_000_000}, "bolt": {"firm_paybill": 50_000}}


@pytest.fixture(scope="module")
def system():
    return CountryTaxBenefitSystem()


def _build(system, situation):
    builder = SimulationBuilder()
    builder.set_default_period(YEAR)
    return builder.build_from_dict(system, situation)


def test_a_firms_block_beside_people_gives_the_firms(system):
    simulation = _build(system, {"people": {"adult": {"age": 40}}, "firms": FIRMS})
    assert simulation.populations["person"].count == 1
    assert simulation.populations["firm"].count == 2
    assert simulation.calculate("firm_paybill", YEAR).tolist() == [1_000_000, 50_000]


def test_a_firms_block_alone_gives_firms_and_no_people(system):
    simulation = _build(system, {"firms": FIRMS})
    assert simulation.populations["person"].count == 0
    assert simulation.populations["household"].count == 0
    assert simulation.populations["firm"].count == 2


def test_variable_only_input_gives_one_firm_per_value(system):
    simulation = _build(system, {"firm_paybill": [1.0, 2.0]})
    assert simulation.populations["firm"].count == 2
    assert np.array_equal(simulation.calculate("firm_paybill", YEAR), [1.0, 2.0])


def test_the_yaml_runner_runs_a_firms_block(system, tmp_path):
    path = tmp_path / "firms.yaml"
    path.write_text(
        yaml.safe_dump(
            [
                {
                    "name": "Firms alone.",
                    "period": YEAR,
                    "input": {"firms": FIRMS},
                    "output": {"firm_paybill": [1_000_000, 50_000]},
                }
            ]
        )
    )
    assert run_tests(system, [str(path)], options={}) == 0
