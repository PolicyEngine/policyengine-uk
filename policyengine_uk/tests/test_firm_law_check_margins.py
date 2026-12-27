"""Every law check can fail.

The YAML runner applies a case's ``absolute_error_margin`` to every output,
and compares a true/false value as 1 or 0. So in a case with a margin of 1 a
wrong flag passes, and so does any rate between 0 and 1, or any amount no
bigger than the margin. Flags and rates therefore sit in cases with no margin
(the runner then allows 0.001), and an amount no bigger than its case's margin
needs a margin of 0.01.
"""

from pathlib import Path

import pytest
import yaml

from policyengine_uk import CountryTaxBenefitSystem

LAW_CHECKS = Path(__file__).parent / "policy" / "baseline" / "firm" / "law_checks"
FILES = sorted(LAW_CHECKS.glob("*.yaml"))
DEFAULT_MARGIN = 0.001


@pytest.fixture(scope="module")
def variables():
    return CountryTaxBenefitSystem().variables


def numbers(value):
    if isinstance(value, dict):
        value = list(value.values())
    for item in value if isinstance(value, list) else [value]:
        if isinstance(item, (int, float)) and not isinstance(item, bool):
            yield item


def cases():
    for path in FILES:
        for case in yaml.safe_load(path.read_text()) or []:
            yield path.name, case


def test_the_law_checks_are_found():
    assert len(FILES) >= 25
    assert sum(1 for _ in cases()) > 1_500


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_margins_are_absolute(path):
    for case in yaml.safe_load(path.read_text()) or []:
        assert "relative_error_margin" not in case, case["name"]


def test_flags_and_rates_have_no_margin(variables):
    loose = []
    for name, case in cases():
        margin = case.get("absolute_error_margin", DEFAULT_MARGIN)
        for output in case.get("output") or {}:
            variable = variables[output]
            if (variable.value_type is bool or variable.unit == "/1") and (
                margin > DEFAULT_MARGIN
            ):
                loose.append((name, case["name"], output, margin))
    assert not loose


def test_no_amount_is_within_its_margin_of_zero():
    loose = []
    for name, case in cases():
        margin = case.get("absolute_error_margin", DEFAULT_MARGIN)
        for output, value in (case.get("output") or {}).items():
            if any(0 < abs(x) <= margin for x in numbers(value)):
                loose.append((name, case["name"], output, margin))
    assert not loose
