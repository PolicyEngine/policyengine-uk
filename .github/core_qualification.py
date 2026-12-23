"""Say which policyengine-core versions CI still has to test, and with what.

policyengine-uk can qualify several core versions at once
(``QUALIFIED_CORE_VERSIONS`` in policyengine_uk/utils/stored_draws.py). The
Python shards in test-suite.yaml run the whole suite on the one version in
uv.lock. The Core job runs the qualification tests below on each of the others:

    python .github/core_qualification.py versions
    python .github/core_qualification.py tests policyengine_uk/tests

``versions`` prints a GitHub Actions output, ``others=["3.49.22"]``, oldest
first. ``tests`` prints the path of each qualification test file.

Standard library only: the job that lists the versions does not install the
package, so this reads the set from the source instead of importing it.
"""

import argparse
import ast
import json
import sys
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
QUALIFIED_VERSIONS_FILE = REPO_ROOT / "policyengine_uk" / "utils" / "stored_draws.py"
LOCK_FILE = REPO_ROOT / "uv.lock"

# Relative to policyengine_uk/tests. The first eight cover how core stores,
# carries and caches inputs; the last two cover inputs that core releases have
# dropped (3.49.19 to 3.49.21) or refused (3.49.27).
QUALIFICATION_TESTS = (
    "test_stored_draw_input_source.py",
    "test_stored_draw_consumers.py",
    "test_stored_draw_core_route.py",
    "test_supplied_input_tightening.py",
    "test_supplied_inputs.py",
    "test_subsample.py",
    "test_input_records.py",
    "code_health/test_stored_draw_reads.py",
    "test_memberless_group_flags.py",
    "test_uc_first_reclaim.py",
)


def version_key(version: str) -> tuple[int, ...]:
    """A key that sorts plain release numbers: 3.49.9 before 3.49.22."""
    return tuple(int(part) for part in version.split("."))


def qualified_versions(source: str) -> list[str]:
    """The versions in ``QUALIFIED_CORE_VERSIONS = frozenset({...})``."""
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "QUALIFIED_CORE_VERSIONS"
            for target in node.targets
        ):
            if (
                isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name)
                and node.value.func.id == "frozenset"
                and len(node.value.args) == 1
            ):
                versions = ast.literal_eval(node.value.args[0])
                if versions:
                    return sorted(versions, key=version_key)
            break
    raise ValueError(
        "QUALIFIED_CORE_VERSIONS must be frozenset({...}) with at least one version."
    )


def locked_version(lock: str) -> str:
    """The policyengine-core version uv.lock installs."""
    versions = [
        package["version"]
        for package in tomllib.loads(lock).get("package", [])
        if package["name"] == "policyengine-core"
    ]
    if len(versions) != 1:
        raise ValueError(f"uv.lock must hold one policyengine-core, not {versions}.")
    return versions[0]


def other_versions(source: str, lock: str) -> list[str]:
    """The qualified versions that the locked environment does not test."""
    locked = locked_version(lock)
    return [version for version in qualified_versions(source) if version != locked]


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("versions", help="print the versions the Core job tests")
    tests = commands.add_parser("tests", help="print the qualification test files")
    tests.add_argument("directory", help="the policyengine_uk/tests directory")
    options = parser.parse_args(arguments)
    if options.command == "versions":
        others = other_versions(
            QUALIFIED_VERSIONS_FILE.read_text(encoding="utf-8"),
            LOCK_FILE.read_text(encoding="utf-8"),
        )
        print(f"others={json.dumps(others)}")
    else:
        for name in QUALIFICATION_TESTS:
            print(f"{options.directory}/{name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
