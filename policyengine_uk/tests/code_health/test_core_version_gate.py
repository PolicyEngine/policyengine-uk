"""policyengine-uk is tested on every policyengine-core version it qualifies.

The stored-draw check (policyengine_uk.utils.stored_draws) reads core's
private members and relies on how core stores, carries and caches inputs.
Tests qualify that behaviour for each exact core version in
QUALIFIED_CORE_VERSIONS, which can hold several. Two rules tie the set to what
is installed:

- The resolver floor in pyproject.toml is the lowest qualified version, so no
  install can choose an older core that the tests no longer check.
- uv.lock holds the highest qualified version. CI runs the whole suite on the
  locked version, so a new version passes the whole suite when it is added.

CI's Core job (.github/workflows/test-suite.yaml) runs the qualification tests
on each other qualified version, on every pull request that changes code. The
test files are listed in .github/core_qualification.py.

To add a newer version, add it to QUALIFIED_CORE_VERSIONS and move uv.lock to
it with ``uv lock --upgrade-package policyengine-core==<version>``. The pull
request's CI then runs the whole suite on that version and the qualification
tests on the others. To add a version below the locked one, first run the whole
suite in CI with uv.lock at that version, and link the run in the pull request.

To drop the lowest version, remove it and raise the floor in pyproject.toml to
the next one, then run ``uv lock``.

The checks run when the tests run, not when policyengine_uk is imported.
"""

import importlib.metadata
import re
from pathlib import Path

import pytest
from packaging.version import Version

from policyengine_uk.utils.stored_draws import QUALIFIED_CORE_VERSIONS

PACKAGE = Path(__file__).resolve().parents[2]
RERUN = (
    "See this file's docstring for how to add a version to "
    "QUALIFIED_CORE_VERSIONS in policyengine_uk/utils/stored_draws.py."
)


def version_problems(qualified, floor, locked) -> list[str]:
    """What stops ``qualified`` from matching the floor and the lock."""
    ordered = sorted(qualified, key=Version)
    problems = []
    if floor != ordered[0]:
        problems.append(
            f"pyproject.toml requires policyengine-core>={floor}, but the lowest "
            f"qualified version is {ordered[0]}. Make them the same, so that no "
            "install chooses an older core that the tests no longer check."
        )
    if locked != ordered[-1]:
        problems.append(
            f"uv.lock holds policyengine-core {locked}, but the highest qualified "
            f"version is {ordered[-1]}. Lock that version, so that CI runs the "
            f"whole suite on it. {RERUN}"
        )
    return problems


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


def test_the_floor_and_the_lock_match_the_qualified_versions():
    floor = resolver_floor(find_checkout_file("pyproject.toml").read_text())
    locked = locked_core_version(find_lock().read_text())
    assert version_problems(QUALIFIED_CORE_VERSIONS, floor, locked) == []


@pytest.mark.parametrize(
    "qualified,floor,locked,problems",
    [
        ({"3.49.22"}, "3.49.22", "3.49.22", 0),
        ({"3.49.22", "3.49.38"}, "3.49.22", "3.49.38", 0),
        # Ordered as versions: 3.49.9 is below 3.49.22.
        ({"3.49.9", "3.49.22", "3.50.0"}, "3.49.9", "3.50.0", 0),
        # A floor below, or above, the lowest qualified version.
        ({"3.49.22", "3.49.38"}, "3.49.12", "3.49.38", 1),
        ({"3.49.22", "3.49.38"}, "3.49.38", "3.49.38", 1),
        # The whole suite would not run on the newest qualified version.
        ({"3.49.22", "3.49.38"}, "3.49.22", "3.49.22", 1),
        # A lock refresh brought in a core that is not qualified.
        ({"3.49.22"}, "3.49.22", "3.49.38", 1),
        ({"3.49.22"}, "3.49.12", "3.49.38", 2),
    ],
)
def test_several_versions_need_the_lowest_as_floor_and_the_highest_locked(
    qualified, floor, locked, problems
):
    assert len(version_problems(qualified, floor, locked)) == problems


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


@pytest.mark.parametrize("cap", ["", ",<3.40"])
def test_the_floor_parser_reads_the_core_requirement(cap):
    pyproject = (
        'dependencies = [\n    "policyengine-core-extra>=9.9.9",\n'
        f'    "policyengine-core>=3.34.3{cap}",\n]\n'
    )
    assert resolver_floor(pyproject) == "3.34.3"
