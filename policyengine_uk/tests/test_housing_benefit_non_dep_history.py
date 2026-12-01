"""Complete historical HB scale, separate from deduction eligibility rules."""

from pathlib import Path

import numpy as np
import pytest
from policyengine_core.parameters.helpers import load_parameter_file

from policyengine_uk.system import system

PATH = (
    Path(__file__).resolve().parents[1]
    / "parameters/gov/dwp/housing_benefit/non_dep_deduction/amount.yaml"
)


@pytest.mark.parametrize(
    "year, thresholds, amounts",
    [
        (
            2015,
            [0, 129, 189, 246, 328, 408],
            [14.55, 33.40, 45.85, 75.05, 85.45, 93.80],
        ),
        (
            2016,
            [0, 133, 195, 253, 338, 420],
            [14.65, 33.65, 46.20, 75.60, 86.10, 94.50],
        ),
        (
            2017,
            [0, 136, 200, 259, 346, 430],
            [14.80, 34.00, 46.65, 76.35, 86.95, 95.45],
        ),
        (
            2018,
            [0, 139, 204, 265, 354, 439],
            [15.25, 35.00, 48.05, 78.65, 89.55, 98.30],
        ),
    ],
)
def test_all_historical_scale_cells(year, thresholds, amounts):
    # SI 2015/457 art 18(3); SI 2016/242 reg 5; SI 2017/260 art 22(4);
    # SI 2018/281 arts 1(2)(h), 23(3) and 24(3).
    # Test the parameter itself, not eligibility or banding.
    scale = load_parameter_file(str(PATH), "hb_non_dep_scale")(f"{year}-04-30")
    assert scale.thresholds == thresholds
    assert scale.amounts == amounts
    np.testing.assert_allclose(
        scale.calc(np.array(thresholds)), amounts, rtol=0, atol=0
    )


@pytest.mark.parametrize("instant", ["2018", "2018-04-30"])
def test_processed_2018_scale_uses_april_commencement(instant):
    # The full processing pipeline backdates parameters to 2015 and samples
    # each fiscal year at 30 April. A June date incorrectly selects 2017 rates.
    scale = system.parameters(instant).gov.dwp.housing_benefit.non_dep_deduction.amount
    assert scale.thresholds == [0, 139, 204, 265, 354, 439]
    assert scale.amounts == [15.25, 35.00, 48.05, 78.65, 89.55, 98.30]
    # SI 2018/281 arts 23(3)(b) and 24(3)(b): £15.25 a week at £100 income.
    np.testing.assert_allclose(scale.calc(np.array([100])) * 52, [793], rtol=0, atol=0)


CURRENT_SCALES = [
    ([0, 149, 217, 283, 377, 469], [15.85, 36.45, 50.05, 81.90, 93.25, 102.35]),
    ([0, 149, 217, 283, 377, 469], [15.95, 36.65, 50.30, 82.30, 93.70, 102.85]),
    ([0, 154, 224, 292, 389, 484], [16.45, 37.80, 51.85, 84.85, 96.60, 106.05]),
    ([0, 162, 236, 308, 410, 511], [18.10, 41.60, 57.10, 93.40, 106.35, 116.75]),
    ([0, 176, 256, 334, 445, 554], [19.30, 44.40, 60.95, 99.65, 113.50, 124.55]),
    ([0, 183, 266, 348, 463, 577], [19.65, 45.15, 62.00, 101.35, 115.45, 126.65]),
    ([0, 192, 279, 365, 485, 605], [20.40, 46.85, 64.35, 105.20, 119.85, 131.45]),
]


@pytest.mark.parametrize(
    "before, start",
    [
        ("2021-04-04", "2021-04-05"),
        ("2022-04-03", "2022-04-04"),
        ("2023-04-02", "2023-04-03"),
        ("2024-03-31", "2024-04-01"),
        ("2025-04-06", "2025-04-07"),
        ("2026-04-05", "2026-04-06"),
    ],
)
def test_scale_starts_on_weekly_rent_commencement(before, start):
    """Apply the weekly-rent rates from each order's commencement date."""
    scale = load_parameter_file(str(PATH), "hb_non_dep_scale")
    year_index = int(start[:4]) - 2020
    prior = scale(before)
    current = scale(start)
    assert (prior.thresholds, prior.amounts) == CURRENT_SCALES[year_index - 1]
    assert (current.thresholds, current.amounts) == CURRENT_SCALES[year_index]
