"""Check the dated Class 1 thresholds and rates at statutory boundaries."""

from pathlib import Path

import pytest
from policyengine_core.parameters import load_parameter_file

import policyengine_uk


CLASS_1 = (
    Path(policyengine_uk.__file__).parent
    / "parameters/gov/hmrc/national_insurance/class_1"
)


@pytest.mark.parametrize(
    "schedule, component, eve, first_day, before, after",
    [
        ("employee", "threshold", "2022-07-05", "2022-07-06", 190, 241.73),
        ("employee", "rate", "2024-01-05", "2024-01-06", 0.12, 0.10),
        ("employee", "rate", "2024-04-05", "2024-04-06", 0.10, 0.08),
        ("employer", "rate", "2025-04-05", "2025-04-06", 0.138, 0.15),
    ],
)
def test_class_1_schedule_changes_on_the_statutory_day(
    schedule, component, eve, first_day, before, after
):
    scale = load_parameter_file(str(CLASS_1 / f"{schedule}_scale.yaml"), schedule)
    leaf = getattr(scale.brackets[1], component)
    assert leaf(eve) == before
    assert leaf(first_day) == after
