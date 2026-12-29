"""The list of tests that show a policyengine-core version works with this model.

pyproject.toml states which core versions policyengine-uk accepts: a minimum,
and every later version except any it excludes because it is known not to work.
policyengine.py chooses the exact core version that ships beside
policyengine-uk. policyengine_uk/tests/core_approval_tests.txt lists the test
files to run on the published wheel with a core version before pinning it
(PolicyEngine/policyengine.py#879), one path below policyengine_uk/tests on each
line. This repository's CI runs the same tests on the core version in uv.lock.

These tests matter because the model relies on more than core's public
behaviour: the stored-draw check (policyengine_uk.utils.stored_draws) reads
core's private members and depends on how core stores, carries and caches
inputs. So a file belongs in the list when it shows that a core release handles
this model's inputs or reforms correctly, and it must run without the dataset
or files outside the package.

To run them on another core version:

    uv run --frozen --extra dev --with 'policyengine-core==<version>' pytest \\
        $(sed 's|^|policyengine_uk/tests/|' policyengine_uk/tests/core_approval_tests.txt) \\
        -n 4

Raise the minimum in pyproject.toml when the model, these tests or the Lint job
need something an older core does not have.
"""

from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2]
APPROVAL_TESTS = PACKAGE / "tests" / "core_approval_tests.txt"


def test_the_approval_list_names_test_files_that_the_package_holds():
    names = APPROVAL_TESTS.read_text(encoding="utf-8").splitlines()
    assert names and len(names) == len(set(names))
    for name in names:
        path = PACKAGE / "tests" / name
        assert path.is_file() and path.name.startswith("test_"), name


def test_the_approval_tests_need_no_dataset():
    """They can then run on the published wheel without credentials for it."""
    for name in APPROVAL_TESTS.read_text(encoding="utf-8").splitlines():
        source = (PACKAGE / "tests" / name).read_text(encoding="utf-8")
        assert "mark.microsimulation" not in source, name


def test_the_approval_tests_expect_no_failure():
    """A strict expected failure fails once core fixes the fault it records.

    The list ships in each release and can't be changed afterwards, so that
    release would then reject a core version that works.
    """
    for name in APPROVAL_TESTS.read_text(encoding="utf-8").splitlines():
        source = (PACKAGE / "tests" / name).read_text(encoding="utf-8")
        assert "mark.xfail" not in source, name
