"""CI tests every policyengine-core version that policyengine-uk qualifies.

The Python shards run the whole suite on the version in uv.lock. The Core job
in test-suite.yaml runs the qualification tests on each other version in
``QUALIFIED_CORE_VERSIONS``, and Result fails unless they all passed.
"""

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest
import yaml

from policyengine_uk.utils.stored_draws import QUALIFIED_CORE_VERSIONS

TESTS_DIR = Path(__file__).resolve().parents[1]
GITHUB_DIR = TESTS_DIR.parents[1] / ".github"
SCRIPT = GITHUB_DIR / "core_qualification.py"

if not GITHUB_DIR.is_dir():
    pytest.skip(
        "the .github folder is not part of an installed package",
        allow_module_level=True,
    )

_spec = importlib.util.spec_from_file_location("core_qualification", SCRIPT)
core_qualification = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(core_qualification)


def lock_text(*versions):
    return "version = 1\n" + "".join(
        f'\n[[package]]\nname = "policyengine-core"\nversion = "{version}"\n'
        for version in versions
    )


def suite_jobs():
    workflow = GITHUB_DIR / "workflows" / "test-suite.yaml"
    return yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]


def step_named(job, name):
    [step] = [step for step in job["steps"] if step.get("name") == name]
    return step


@pytest.mark.parametrize(
    "qualified,locked,others",
    [
        ('{"3.49.22"}', "3.49.22", []),
        ('{"3.49.22", "3.49.38"}', "3.49.38", ["3.49.22"]),
        # Sorted as versions, not as text.
        ('{"3.50.0", "3.49.22", "3.49.9"}', "3.50.0", ["3.49.9", "3.49.22"]),
    ],
)
def test_the_core_job_tests_each_qualified_version_that_is_not_locked(
    qualified, locked, others
):
    source = f"import os\nQUALIFIED_CORE_VERSIONS = frozenset({qualified})\n"
    assert core_qualification.other_versions(source, lock_text(locked)) == others


@pytest.mark.parametrize(
    "source",
    [
        "",
        "QUALIFIED_CORE_VERSIONS = frozenset(set_elsewhere())\n",
        'QUALIFIED_CORE_VERSIONS = {"3.49.22"}\n',
        "QUALIFIED_CORE_VERSIONS = frozenset(())\n",
    ],
)
def test_a_set_the_script_cannot_read_is_an_error(source):
    with pytest.raises(ValueError):
        core_qualification.qualified_versions(source)


@pytest.mark.parametrize("versions", [(), ("3.49.22", "3.49.38")])
def test_a_lock_without_exactly_one_core_is_an_error(versions):
    with pytest.raises(ValueError):
        core_qualification.locked_version(lock_text(*versions))


def test_the_script_reads_the_versions_the_package_declares():
    source = core_qualification.QUALIFIED_VERSIONS_FILE.read_text(encoding="utf-8")
    assert set(core_qualification.qualified_versions(source)) == (
        QUALIFIED_CORE_VERSIONS
    )


def test_the_versions_command_prints_a_workflow_output(capsys):
    assert core_qualification.main(["versions"]) == 0
    name, _, value = capsys.readouterr().out.strip().partition("=")
    assert name == "others"
    assert set(json.loads(value)) < QUALIFIED_CORE_VERSIONS


def test_every_qualification_test_file_exists(capsys):
    assert core_qualification.main(["tests", str(TESTS_DIR)]) == 0
    paths = capsys.readouterr().out.split()
    assert len(paths) == len(set(paths)) == len(core_qualification.QUALIFICATION_TESTS)
    assert [path for path in paths if not Path(path).is_file()] == []


def test_the_core_job_runs_on_each_listed_version():
    jobs = suite_jobs()
    versions, core = jobs["Core-versions"], jobs["Core"]
    listing = step_named(versions, "List the qualified core versions to test")
    assert versions["outputs"]["others"] == (
        f"${{{{ steps.{listing['id']}.outputs.others }}}}"
    )
    assert core["needs"] == "Core-versions"
    assert core["strategy"]["matrix"]["core"] == (
        "${{ fromJSON(needs.Core-versions.outputs.others) }}"
    )
    # One failing version must not hide another's result.
    assert core["strategy"]["fail-fast"] is False
    install = step_named(core, "Install the core version")
    assert install["env"]["CORE"] == "${{ matrix.core }}"


@pytest.mark.parametrize(
    "versions,others,core,passes",
    [
        ("success", "[]", "skipped", True),
        ("success", '["3.49.22"]', "success", True),
        ("success", '["3.49.22"]', "failure", False),
        # A version that should have been tested was not.
        ("success", '["3.49.22"]', "skipped", False),
        ("failure", "", "skipped", False),
    ],
)
def test_result_requires_every_qualified_version_to_pass(
    versions, others, core, passes
):
    result = suite_jobs()["Result"]
    assert {"Core-versions", "Core"} <= set(result["needs"])
    step = step_named(result, "Check that every qualified core version passed")
    assert step["env"] == {
        "VERSIONS_RESULT": "${{ needs.Core-versions.result }}",
        "OTHERS": "${{ needs.Core-versions.outputs.others }}",
        "CORE_RESULT": "${{ needs.Core.result }}",
    }
    finished = subprocess.run(
        ["bash", "-e", "-c", step["run"]],
        env={"VERSIONS_RESULT": versions, "OTHERS": others, "CORE_RESULT": core},
        capture_output=True,
        text=True,
    )
    assert (finished.returncode == 0) is passes, finished.stdout + finished.stderr
