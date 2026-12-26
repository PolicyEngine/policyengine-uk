"""Structural tests for parameter metadata."""

import re
from pathlib import Path
from datetime import date

import pytest
import yaml

PARAMETERS_ROOT = Path(__file__).resolve().parent.parent / "parameters"


class _DescriptionLoader(yaml.SafeLoader):
    """Inspect prose without constructing datetime objects for policy date keys."""


_DescriptionLoader.add_constructor(
    "tag:yaml.org,2002:timestamp",
    lambda loader, node: loader.construct_scalar(node),
)


def _yaml_files():
    """Core loads parameters from .yaml and .yml files."""
    return sorted(
        path
        for suffix in ("yaml", "yml")
        for path in PARAMETERS_ROOT.rglob(f"*.{suffix}")
    )


def _parameter_files_with_descriptions():
    files = []
    errors = []
    for path in _yaml_files():
        try:
            data = yaml.load(path.read_text(), Loader=_DescriptionLoader)
        except (OSError, UnicodeError, yaml.YAMLError) as error:
            errors.append(f"{path.relative_to(PARAMETERS_ROOT)}: {error}")
            continue
        if data is None and path.stem == "index":
            data = {}
        if not isinstance(data, dict):
            errors.append(f"{path.relative_to(PARAMETERS_ROOT)}: expected a mapping")
            continue
        required = "values" in data or "brackets" in data
        if "values" in data and "brackets" in data:
            errors.append(
                f"{path.relative_to(PARAMETERS_ROOT)}: both values and brackets"
            )
        if "values" in data and not isinstance(data["values"], dict):
            errors.append(
                f"{path.relative_to(PARAMETERS_ROOT)}: values must be a mapping"
            )
        if "brackets" in data and not isinstance(data["brackets"], list):
            errors.append(
                f"{path.relative_to(PARAMETERS_ROOT)}: brackets must be a list"
            )
        if "description" not in data and not required:
            continue
        description = data.get("description")
        if not isinstance(description, str) or not description.strip():
            errors.append(
                f"{path.relative_to(PARAMETERS_ROOT)}: description must be a nonempty string"
            )
            continue
        files.append((path, description.strip()))
    assert not errors, "Invalid parameter description metadata:\n" + "\n".join(errors)
    return files


def test_parameter_descriptions_end_with_period():
    """Every parameter description must end with a period — see #340."""
    offenders = [
        path.relative_to(PARAMETERS_ROOT)
        for path, description in _parameter_files_with_descriptions()
        if not description.endswith(".")
    ]
    assert not offenders, (
        "Parameter descriptions should end with a period for consistency. "
        f"{len(offenders)} file(s) do not:\n" + "\n".join(f"  - {p}" for p in offenders)
    )


def _nested_descriptions(node, keys=()):
    """Yield (path, description) for each description below the top level."""
    if isinstance(node, dict):
        children = node.items()
    elif isinstance(node, list):
        children = enumerate(node)
    else:
        return
    for key, child in children:
        path = (*keys, str(key))
        if key == "description" and keys:
            yield ".".join(path), child
        else:
            yield from _nested_descriptions(child, path)


def test_nested_parameter_descriptions_end_with_period():
    """A description in a table, a bracket or index metadata does too: see #339."""
    offenders = [
        f"{path.relative_to(PARAMETERS_ROOT)}: {keys}"
        for path in _yaml_files()
        for keys, description in _nested_descriptions(
            yaml.load(path.read_text(), Loader=_DescriptionLoader)
        )
        if not isinstance(description, str) or not description.strip().endswith(".")
    ]
    assert not offenders, (
        "Nested parameter descriptions should be text that ends with a period. "
        f"{len(offenders)} do not:\n" + "\n".join(f"  - {o}" for o in offenders)
    )


@pytest.mark.parametrize(
    "contents,keys",
    [
        (
            "description: A table.\nCHILD:\n  description: No period\n"
            "  values: {0000-01-01: 1}\n",
            "CHILD.description",
        ),
        (
            "description: A scale.\nbrackets:\n"
            "  - rate: {description: A rate., values: {2026-01-01: 0}}\n"
            "  - rate: {description: No period, values: {2026-01-01: 1}}\n",
            "brackets.1.rate.description",
        ),
        ("metadata: {description: No period}\n", "metadata.description"),
        ("A:\n  B:\n    description: No period\n", "A.B.description"),
        ("CHILD:\n  description: null\n", "CHILD.description"),
        ("CHILD:\n  description: '  '\n", "CHILD.description"),
    ],
    ids=["table", "bracket", "index-metadata", "two-levels", "null", "blank"],
)
def test_nested_description_checker_reports_file_and_key(
    tmp_path, monkeypatch, contents, keys
):
    parameter = tmp_path / "invalid.yaml"
    parameter.write_text(contents)
    monkeypatch.setitem(globals(), "PARAMETERS_ROOT", tmp_path)

    # pytest indents the lines of a failure message, so allow any number of spaces.
    only_offender = (
        r"1 do not:\n +" + re.escape(f"- invalid.yaml: {keys}") + r"(?:\n|$)"
    )
    with pytest.raises(AssertionError, match=only_offender):
        test_nested_parameter_descriptions_end_with_period()


@pytest.mark.parametrize(
    "contents",
    [
        "description: A table.\nCHILD:\n  description: A child.\n",
        "CHILD:\n  values: {0000-01-01: 1}\n",
        "description: A top-level description is checked by the other test\n",
        "",
    ],
    ids=["with-period", "no-description", "top-level-only", "empty-file"],
)
def test_nested_description_checker_accepts(tmp_path, monkeypatch, contents):
    (tmp_path / "valid.yaml").write_text(contents)
    monkeypatch.setitem(globals(), "PARAMETERS_ROOT", tmp_path)

    test_nested_parameter_descriptions_end_with_period()


@pytest.mark.parametrize(
    "contents,check",
    [
        (
            "description: No period\nvalues: {2026-01-01: 1}\n",
            test_parameter_descriptions_end_with_period,
        ),
        (
            "CHILD:\n  description: No period\n  values: {2026-01-01: 1}\n",
            test_nested_parameter_descriptions_end_with_period,
        ),
    ],
    ids=["top-level", "nested"],
)
def test_description_checkers_read_yml_files(tmp_path, monkeypatch, contents, check):
    (tmp_path / "invalid.yml").write_text(contents)
    monkeypatch.setitem(globals(), "PARAMETERS_ROOT", tmp_path)

    with pytest.raises(AssertionError, match="invalid.yml"):
        check()


@pytest.mark.parametrize(
    "contents",
    [
        "description: Missing final punctuation\nvalues:\n  0000-01-01: 1\n",
        "description: [invalid YAML\n",
        "values:\n  2026-01-01: 1\n",
        "description: '  '\nvalues:\n  2026-01-01: 1\n",
        "description: true\nvalues:\n  2026-01-01: 1\n",
        "description: 2\nvalues:\n  2026-01-01: 1\n",
        "description: null\nvalues:\n  2026-01-01: 1\n",
        "description: [A description.]\nvalues:\n  2026-01-01: 1\n",
        "brackets: []\n",
        "- Not a parameter mapping.\n",
        "description: A scale.\nbrackets: {}\n",
        "description: A value.\nvalues: []\n",
        "description: Ambiguous record.\nvalues: {}\nbrackets: []\n",
    ],
    ids=[
        "zero-year-punctuation",
        "malformed-yaml",
        "missing-scalar-description",
        "blank-description",
        "boolean-description",
        "numeric-description",
        "null-description",
        "list-description",
        "missing-scale-description",
        "sequence-root",
        "invalid-brackets-shape",
        "invalid-values-shape",
        "ambiguous-value-and-scale",
    ],
)
def test_description_checker_reports_invalid_file(tmp_path, monkeypatch, contents):
    parameter = tmp_path / "invalid.yaml"
    parameter.write_text(contents)
    monkeypatch.setitem(globals(), "PARAMETERS_ROOT", tmp_path)

    with pytest.raises(AssertionError, match="invalid.yaml"):
        test_parameter_descriptions_end_with_period()


@pytest.mark.parametrize(
    "filename,contents,expected_description",
    [
        (
            "value.yaml",
            "description: A dated value.\nvalues:\n  0000-01-01: 1\n",
            "A dated value.",
        ),
        (
            "value.yaml",
            "description: A dated value.\nvalues:\n  2026-01-01: true\n",
            "A dated value.",
        ),
        (
            "scale.yaml",
            "description: A scale.\nbrackets:\n  - threshold: {2026-01-01: 0}\n    rate: {2026-01-01: 0.2}\n",
            "A scale.",
        ),
        ("index.yaml", "metadata: {label: A container}\n", None),
        ("index.yml", "", None),
        ("table.yaml", "CHILD:\n  values: {2026-01-01: 1}\n", None),
        (
            "table.yaml",
            "description: A table.\nCHILD:\n  values: {2026-01-01: 1}\n",
            "A table.",
        ),
        (
            "value.yaml",
            "<<: &defaults\n  description: An inherited description.\nvalues: {2026-01-01: 1}\n",
            "An inherited description.",
        ),
        (
            "value.yaml",
            "description: Superseded text\ndescription: Effective text.\nvalues: {2026-01-01: 1}\n",
            "Effective text.",
        ),
    ],
    ids=[
        "zero-year",
        "ordinary-date",
        "scale",
        "index",
        "empty-yml-index",
        "nested-table",
        "described-table",
        "yaml-merge",
        "duplicate-description",
    ],
)
def test_description_checker_preserves_supported_shapes(
    tmp_path, monkeypatch, filename, contents, expected_description
):
    parameter = tmp_path / filename
    parameter.write_text(contents)
    monkeypatch.setitem(globals(), "PARAMETERS_ROOT", tmp_path)

    test_parameter_descriptions_end_with_period()
    expected = (
        [] if expected_description is None else [(parameter, expected_description)]
    )
    assert _parameter_files_with_descriptions() == expected


def test_description_check_keeps_global_safe_loader_types(tmp_path, monkeypatch):
    sample = "when: 2026-01-01\nenabled: true\namount: 2.5\noptional: null\n"
    before = yaml.safe_load(sample)
    parameter = tmp_path / "value.yaml"
    parameter.write_text("description: A dated value.\nvalues: {0000-01-01: 1}\n")
    monkeypatch.setitem(globals(), "PARAMETERS_ROOT", tmp_path)

    test_parameter_descriptions_end_with_period()

    assert yaml.safe_load(sample) == before
    assert isinstance(before["when"], date)
    assert before["enabled"] is True
    assert isinstance(before["amount"], float)
    assert before["optional"] is None
    with pytest.raises(ValueError, match="year 0"):
        yaml.safe_load("when: 0000-01-01\n")


def test_description_checker_checks_parameters_below_tests_ancestor(
    tmp_path, monkeypatch
):
    root = tmp_path / "tests" / "parameters"
    root.mkdir(parents=True)
    parameter = root / "invalid.yaml"
    parameter.write_text(
        "description: Missing final punctuation\nvalues: {0000-01-01: 1}\n"
    )
    monkeypatch.setitem(globals(), "PARAMETERS_ROOT", root)

    assert _yaml_files() == [parameter]
    with pytest.raises(AssertionError, match="invalid.yaml"):
        test_parameter_descriptions_end_with_period()
