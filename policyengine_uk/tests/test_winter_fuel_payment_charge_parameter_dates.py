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


@pytest.mark.parametrize(
    ("name", "before", "after"),
    [
        ("in_effect", False, True),
        ("income_threshold", None, 35_000),
        (
            "relevant_benefits",
            None,
            [
                "is_on_income_support",
                "is_on_income_based_jsa",
                "is_on_pension_credit",
                "is_on_income_related_esa",
                "is_on_universal_credit",
            ],
        ),
    ],
    ids=["switch", "threshold", "benefits"],
)
def test_winter_fuel_payment_charge_parameters_start_on_6_april_2025(
    charge_parameters, name, before, after
):
    # Finance Act 2026, Schedule 10 paragraph 5 applies the charge from 2025-26.
    parameter = charge_parameters.children[name]
    assert parameter("2025-04-05") == before
    assert parameter("2025-04-06") == after
