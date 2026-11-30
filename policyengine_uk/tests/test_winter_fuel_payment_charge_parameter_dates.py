from pathlib import Path

import pytest
from policyengine_core.parameters import ParameterNode


@pytest.fixture(scope="module")
def charge_parameters():
    return ParameterNode(
        directory_path=str(
            Path(__file__).resolve().parents[1]
            / "parameters/gov/hmrc/income_tax/charges/winter_fuel_payment"
        )
    )


@pytest.mark.parametrize("name", ("in_effect", "income_threshold", "relevant_benefits"))
def test_winter_fuel_payment_charge_parameters_start_on_6_april_2025(
    charge_parameters, name
):
    # Finance Act 2026, Schedule 10 paragraph 5 applies the charge from 2025-26.
    parameter = charge_parameters.children[name]
    assert not parameter("2025-04-05")
    assert parameter("2025-04-06")
