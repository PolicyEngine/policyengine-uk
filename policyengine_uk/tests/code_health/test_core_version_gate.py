"""policyengine-uk runs only on a policyengine-core version it has qualified.

The stored-draw check (policyengine_uk.utils.stored_draws) reads core's
private members and relies on how core stores, carries and caches inputs.
Tests qualify that behaviour for the one exact core version in
QUALIFIED_CORE_VERSIONS, and the resolver floor in pyproject.toml names that
version, so no install can choose an older core that the tests no longer check.

The lock and installed-core checks fail on any other version, including a
new core that a lock refresh brings in. To move to a new version, run these on
that exact version, then make it the one version in QUALIFIED_CORE_VERSIONS
and the floor in pyproject.toml. Record the core version, PolicyEngine UK
commit, commands and results in the qualifying PR's test plan.

    uv run --frozen --extra dev --with 'policyengine-core==<version>' pytest \
        $(sed 's|^|policyengine_uk/tests/|' policyengine_uk/tests/core_approval_tests.txt) \
        -n 4

policyengine_uk/tests/core_approval_tests.txt lists the test files, one path
below policyengine_uk/tests on each line. The wheel holds that list and the
tests, and policyengine.py runs them from the published wheel on each core
version it considers pinning beside policyengine-uk. So a file belongs in the
list when it shows that a core release handles this model's inputs or reforms
correctly, and it must run without the dataset or files outside the package.

The checks run when the tests run, not when policyengine_uk is imported.
"""

import importlib.metadata
import re
from pathlib import Path

import pytest

from policyengine_uk.utils.stored_draws import QUALIFIED_CORE_VERSIONS

PACKAGE = Path(__file__).resolve().parents[2]
RERUN = (
    "Run the stored-draw qualification tests on that exact version (see this "
    "file's docstring) before making it the qualified version in "
    "policyengine_uk/utils/stored_draws.py and the floor in pyproject.toml."
)


def locked_core_version(lock_text: str) -> str:
    match = re.search(
        r'^\[\[package\]\]\nname = "policyengine-core"\nversion = "([^"]+)"',
        lock_text,
        re.MULTILINE,
    )
    assert match, "uv.lock names no policyengine-core package."
    return match.group(1)


def resolver_floor(pyproject_text: str) -> str:
    match = re.search(
        r'"policyengine-core>=([^",;\s]+)(?:,<[^",;\s]+)?"', pyproject_text
    )
    assert match, "pyproject.toml declares no policyengine-core floor."
    return match.group(1)


def find_checkout_file(name: str) -> Path:
    """``name`` beside the source tree, or in the directory the tests run
    from: a test of the built wheel runs from the checkout, whose lock
    installed the environment."""
    for directory in (PACKAGE.parent, Path.cwd()):
        candidate = directory / name
        if candidate.is_file():
            return candidate
    raise AssertionError(
        f"No {name} beside {PACKAGE} or in {Path.cwd()}: run the tests from "
        "the checkout whose lock installed this environment."
    )


def find_lock() -> Path:
    return find_checkout_file("uv.lock")


def test_the_locked_core_is_qualified():
    version = locked_core_version(find_lock().read_text())
    assert version in QUALIFIED_CORE_VERSIONS, (
        f"uv.lock holds policyengine-core {version}, which is not in "
        f"{sorted(QUALIFIED_CORE_VERSIONS)}. {RERUN}"
    )


def test_the_installed_core_is_qualified():
    version = importlib.metadata.version("policyengine-core")
    assert version in QUALIFIED_CORE_VERSIONS, (
        f"policyengine-core {version} is installed, which is not in "
        f"{sorted(QUALIFIED_CORE_VERSIONS)}. {RERUN}"
    )


def test_the_lock_parser_reads_the_core_entry():
    lock = (
        '[[package]]\nname = "policyengine-core-extra"\nversion = "9.9.9"\n\n'
        '[[package]]\nname = "policyengine-core"\nversion = "3.34.3"\n'
    )
    assert locked_core_version(lock) == "3.34.3"
    assert "3.34.3" not in QUALIFIED_CORE_VERSIONS


def test_the_resolver_floor_is_the_one_qualified_version():
    floor = resolver_floor(find_checkout_file("pyproject.toml").read_text())
    assert QUALIFIED_CORE_VERSIONS == frozenset({floor}), (
        f"pyproject.toml requires policyengine-core>={floor}, but "
        f"QUALIFIED_CORE_VERSIONS is {sorted(QUALIFIED_CORE_VERSIONS)}. Qualify "
        "one core version and make it the floor, so that no install chooses a "
        "core the tests no longer check."
    )


@pytest.mark.parametrize("cap", ["", ",<3.40"])
def test_the_floor_parser_reads_the_core_requirement(cap):
    pyproject = (
        'dependencies = [\n    "policyengine-core-extra>=9.9.9",\n'
        f'    "policyengine-core>=3.34.3{cap}",\n]\n'
    )
    assert resolver_floor(pyproject) == "3.34.3"


APPROVAL_TESTS = PACKAGE / "tests" / "core_approval_tests.txt"


def test_the_approval_list_names_test_files_that_the_package_holds():
    names = APPROVAL_TESTS.read_text(encoding="utf-8").splitlines()
    assert names and len(names) == len(set(names))
    for name in names:
        path = PACKAGE / "tests" / name
        assert path.is_file() and path.name.startswith("test_"), name


def test_the_approval_tests_need_no_dataset():
    """policyengine.py runs them without credentials for the dataset."""
    for name in APPROVAL_TESTS.read_text(encoding="utf-8").splitlines():
        source = (PACKAGE / "tests" / name).read_text(encoding="utf-8")
        assert "mark.microsimulation" not in source, name
