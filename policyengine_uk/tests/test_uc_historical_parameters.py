"""Check statutory dates before the annual model samples its parameters."""

from datetime import date, timedelta
from itertools import pairwise
from pathlib import Path

import pytest
from policyengine_core.parameters import load_parameter_file

UC_PARAMETERS = Path(__file__).parents[1] / "parameters/gov/dwp/universal_credit"

# The first observations are the rates carried forward from 2019.
APRIL_DATES = (
    "2019-04-30",
    "2020-04-06",
    "2021-04-12",
    "2022-04-11",
    "2023-04-10",
    "2024-04-08",
    "2025-04-07",
)
STANDARD_ALLOWANCE_DATES = (*APRIL_DATES[:3], "2021-10-06", *APRIL_DATES[3:])
WORK_ALLOWANCE_DATES = (*APRIL_DATES[:3], "2021-11-24", *APRIL_DATES[3:])
CHILDCARE_DATES = (APRIL_DATES[0], "2023-06-28", *APRIL_DATES[-2:])

# Read the amounts and commencement provisions in the 2020 to 2025 uprating
# orders and SI 2020/371, 2020/397, 2021/313, 2021/1283 and 2023/593.
RATE_SERIES = (
    (
        "standard_allowance/amount",
        "SINGLE_YOUNG",
        STANDARD_ALLOWANCE_DATES,
        (251.77, 342.72, 344.00, 257.33, 265.31, 292.11, 311.68, 316.98),
    ),
    (
        "standard_allowance/amount",
        "SINGLE_OLD",
        STANDARD_ALLOWANCE_DATES,
        (317.82, 409.89, 411.51, 324.84, 334.91, 368.74, 393.45, 400.14),
    ),
    (
        "standard_allowance/amount",
        "COUPLE_YOUNG",
        STANDARD_ALLOWANCE_DATES,
        (395.20, 488.59, 490.60, 403.93, 416.45, 458.51, 489.23, 497.55),
    ),
    (
        "standard_allowance/amount",
        "COUPLE_OLD",
        STANDARD_ALLOWANCE_DATES,
        (498.89, 594.04, 596.58, 509.91, 525.72, 578.82, 617.60, 628.10),
    ),
    (
        "elements/child/first/higher_amount",
        None,
        APRIL_DATES,
        (277.08, 281.25, 282.50, 290.00, 315.00, 333.33, 339.00),
    ),
    (
        "elements/child/amount",
        None,
        APRIL_DATES,
        (231.67, 235.83, 237.08, 244.58, 269.58, 287.92, 292.81),
    ),
    (
        "elements/child/disabled/amount",
        None,
        APRIL_DATES,
        (126.11, 128.25, 128.89, 132.89, 146.31, 156.11, 158.76),
    ),
    (
        "elements/child/severely_disabled/amount",
        None,
        APRIL_DATES,
        (392.08, 400.29, 402.41, 414.88, 456.89, 487.58, 495.87),
    ),
    (
        "elements/disabled/saved_lcw_amount",
        None,
        APRIL_DATES,
        (126.11, 128.25, 128.89, 132.89, 146.31, 156.11, 158.76),
    ),
    (
        "elements/disabled/amount",
        None,
        APRIL_DATES,
        (336.20, 341.92, 343.63, 354.28, 390.06, 416.19, 423.27),
    ),
    (
        "elements/carer/amount",
        None,
        APRIL_DATES,
        (160.20, 162.92, 163.73, 168.81, 185.86, 198.31, 201.68),
    ),
    (
        "elements/childcare/cap",
        "1",
        CHILDCARE_DATES,
        (646.35, 950.92, 1014.63, 1031.88),
    ),
    (
        "elements/childcare/cap",
        "2",
        CHILDCARE_DATES,
        (1108.04, 1630.15, 1739.37, 1768.94),
    ),
    (
        "elements/housing/non_dep_deduction/amount",
        None,
        APRIL_DATES,
        (73.89, 75.15, 75.53, 77.87, 85.73, 91.47, 93.02),
    ),
    (
        "means_test/work_allowance",
        "with_housing",
        WORK_ALLOWANCE_DATES,
        (287, 292, 293, 335, 344, 379, 404, 411),
    ),
    (
        "means_test/work_allowance",
        "without_housing",
        WORK_ALLOWANCE_DATES,
        (503, 512, 515, 557, 573, 631, 673, 684),
    ),
    ("means_test/reduction_rate", None, (APRIL_DATES[0], "2021-11-24"), (0.63, 0.55)),
)


@pytest.mark.parametrize(
    "path,child,start,previous,amount",
    [
        pytest.param(
            path, child, start, previous, amount, id=f"{path}/{child or ''}{start}"
        )
        for path, child, dates, values in RATE_SERIES
        for (_, previous), (start, amount) in pairwise(zip(dates, values, strict=True))
    ],
)
def test_uc_rates_change_at_the_statutory_cutoff(path, child, start, previous, amount):
    parameter = load_parameter_file(str(UC_PARAMETERS / f"{path}.yaml"), path)
    if child is not None:
        parameter = parameter.children[child]

    day_before = (date.fromisoformat(start) - timedelta(days=1)).isoformat()
    assert parameter(day_before) == previous
    assert parameter(start) == amount
