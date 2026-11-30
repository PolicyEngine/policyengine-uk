"""Ordinary Housing Benefit tariff thresholds at their statutory dates."""

from pathlib import Path

import pytest
import yaml
from policyengine_core.parameters import Parameter

CAPITAL_PATH = (
    Path(__file__).resolve().parents[1]
    / "parameters/gov/dwp/housing_benefit/means_test/capital"
)


@pytest.mark.parametrize(
    "scheme, instant, expected",
    [
        ("working_age", "2006-03-06", 3000),
        ("working_age", "2006-03-31", 3000),
        ("working_age", "2006-04-01", 6000),
        ("pension_age", "2006-04-10", 6000),
        ("pension_age", "2009-11-01", 6000),
        ("pension_age", "2009-11-02", 10000),
        ("pension_age", "2015-04-30", 10000),
        ("pension_age", "2026-04-30", 10000),
    ],
)
def test_ordinary_threshold_history(scheme, instant, expected):
    # SI 2006/217 Sch 2 para 28 raises the working-age threshold on 1 April.
    # SI 2009/1676 reg 5 raises the pension-age threshold on 2 November 2009.
    path = CAPITAL_PATH / scheme / "tariff_income" / "threshold.yaml"
    data = yaml.safe_load(path.read_text())
    data["values"] = {str(date): value for date, value in data["values"].items()}
    threshold = Parameter("tariff_threshold", data=data)
    assert threshold(instant) == expected
