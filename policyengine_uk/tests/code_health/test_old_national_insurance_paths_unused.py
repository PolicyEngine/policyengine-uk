"""No code here may name a National Insurance rate or threshold by its old path.

National Insurance rates and thresholds are stored in three parameter scales,
such as ``class_1.employee_scale``. Ten older paths, such as
``class_1.rates.employee.main``, still reach the same numbers, so that reforms
written elsewhere keep working. policyengine-uk's own formulas, reforms and
parameter files use the scale paths, so the old ones can be removed later.

A formula, which reads the parameters at a date, writes
``class_1.employee_scale.components[1].rate``. A reform, which names a
parameter in the whole tree, writes ``class_1.employee_scale[1].rate``. The
table in ``docs/book/programs/gov/hmrc/national-insurance-scales.md`` lists
the scale path for each old one.

The search reads text, so it does not find a path put together in steps, such
as ``thresholds = class_1.thresholds`` and then ``thresholds.primary_threshold``.
"""

import re
from pathlib import Path

import pytest

PACKAGE_ROOT = Path(__file__).resolve().parents[2]

OLD_PATHS = (
    "class_1.rates.employee.main",
    "class_1.rates.employee.additional",
    "class_1.rates.employer",
    "class_1.thresholds.primary_threshold",
    "class_1.thresholds.upper_earnings_limit",
    "class_1.thresholds.secondary_threshold",
    "class_4.rates.main",
    "class_4.rates.additional",
    "class_4.thresholds.lower_profits_limit",
    "class_4.thresholds.upper_profits_limit",
)

# The files that define the old paths. Either may not exist.
DEFINING_FILES = {
    PACKAGE_ROOT / "utils" / "ni_parameter_scales.py",
    PACKAGE_ROOT / "parameter_aliases.py",
}

# Python code may break a path over several lines at its dots, and may give the
# parameters a prefixed name, such as ``baseline_class_1``.
OLD_PATH_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])(?:"
    + "|".join(r"\s*\.\s*".join(path.split(".")) for path in OLD_PATHS)
    + r")\b"
)


def find_old_paths(source_text: str) -> list[tuple[int, str]]:
    """The row on which each old path starts, and the path."""
    return [
        (
            source_text.count("\n", 0, match.start()) + 1,
            re.sub(r"\s", "", match.group()),
        )
        for match in OLD_PATH_PATTERN.finditer(source_text)
    ]


@pytest.mark.parametrize("old_path", OLD_PATHS)
def test_the_search_finds_an_old_path_in_each_form(old_path):
    broken_over_rows = old_path.replace(".", "\n    .")
    source_text = (
        f"rate = ni.{old_path} * 2\n"
        f"gov.hmrc.national_insurance.{old_path}: 0.1\n"
        f"value = (\n    ni.{broken_over_rows}\n)\n"
        f"baseline_rate = baseline_{old_path}\n"
    )

    rows = [1, 2, 4, 6 + old_path.count(".")]
    assert find_old_paths(source_text) == [(row, old_path) for row in rows]


def test_no_code_names_an_old_national_insurance_path():
    source_files = [
        path
        for pattern in ("*.py", "*.yaml")
        for path in sorted(PACKAGE_ROOT.rglob(pattern))
        if "tests" not in path.relative_to(PACKAGE_ROOT).parts
        and path not in DEFINING_FILES
    ]
    assert source_files, f"No source files found under {PACKAGE_ROOT}."

    uses = [
        f"{path.relative_to(PACKAGE_ROOT)}:{row}: {old_path}"
        for path in source_files
        for row, old_path in find_old_paths(path.read_text(encoding="utf-8"))
    ]

    assert not uses, (
        "These name a National Insurance rate or threshold by its old path. "
        "Use the scale path that docs/book/programs/gov/hmrc/"
        "national-insurance-scales.md gives for it. In a formula, write "
        "employee_scale.components[1] for employee_scale[1]:\n" + "\n".join(uses)
    )
