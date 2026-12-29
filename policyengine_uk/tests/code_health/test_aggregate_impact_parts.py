"""The Aggregate impact workflow's part jobs, and what starts a run.

The counted-once check and the standard reforms are the long parts of a
measurement. The workflow measures each side's share of them in a job of its
own (``parts``), and the report job measures current law for both sides,
combines each side's parts and compares the two. These tests hold the
workflow to:

1. A pull request that changes only tests starts no run, though a change to
   the dataset pin still does.
2. Household-level detail stays on the report job's runner. A part job
   measures no current-law households, uploads only its result.json, and
   keeps it for a day; nothing caches the dataset.
3. Every step that reads the dataset has the token, and a run with no data
   access starts no part job.
4. Every job measures the commits that the first job chose, and the report
   runs after a failed part, so that the failure is reported.
"""

import re
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
WORKFLOW = REPO / ".github" / "workflows" / "aggregate-impact.yaml"

if not WORKFLOW.exists():
    pytest.skip(
        "the .github folder is not part of an installed package",
        allow_module_level=True,
    )

MEASURES = "-m pe_uk_aggregate_impact measure"


def workflow():
    return yaml.safe_load(WORKFLOW.read_text())


def jobs():
    return workflow()["jobs"]


def trigger_paths():
    # PyYAML reads the key "on" as True.
    return workflow()[True]["pull_request"]["paths"]


def _pattern(glob: str) -> re.Pattern:
    """A GitHub path filter as a regular expression: ``**`` matches any
    characters, ``*`` and ``?`` any but a slash."""
    out = ""
    index = 0
    while index < len(glob):
        if glob.startswith("**", index):
            out += ".*"
            index += 2
        elif glob[index] == "*":
            out += "[^/]*"
            index += 1
        elif glob[index] == "?":
            out += "[^/]"
            index += 1
        else:
            out += re.escape(glob[index])
            index += 1
    return re.compile(out + r"\Z")


def starts_a_run(path: str, patterns) -> bool:
    """Whether a pull request changing only ``path`` starts the workflow.

    GitHub reads the patterns in order: a path is included when the last
    pattern that matches it is not a negation (one starting with ``!``).
    """
    included = False
    for pattern in patterns:
        negated = pattern.startswith("!")
        if _pattern(pattern[1:] if negated else pattern).match(path):
            included = not negated
    return included


@pytest.mark.parametrize(
    "path, starts",
    [
        ("policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax.yaml", False),
        ("policyengine_uk/tests/code_health/test_aggregate_impact_workflow.py", False),
        (
            "policyengine_uk/tests/aggregate_impact/test_aggregate_impact_merge.py",
            False,
        ),
        ("policyengine_uk/tests/conftest.py", False),
        ("policyengine_uk/tests/certified_dataset.yaml", True),
        ("policyengine_uk/variables/gov/hmrc/income_tax/income_tax.py", True),
        ("policyengine_uk/parameters/gov/hmrc/income_tax/rates/uk.yaml", True),
        ("policyengine_uk/utils/aggregate_impact/measure.py", True),
        ("policyengine_uk/data/fiscal_partition.yaml", True),
        ("pyproject.toml", True),
        ("uv.lock", True),
        (".github/workflows/aggregate-impact.yaml", True),
        ("changelog.d/aggregate-impact-part-jobs.changed.md", False),
        ("docs/book/index.md", False),
    ],
)
def test_a_change_to_tests_only_starts_no_measurement(path, starts):
    assert starts_a_run(path, trigger_paths()) == starts


def test_the_trigger_paths_leave_out_tests_after_the_model_and_keep_the_pin():
    paths = trigger_paths()
    model = paths.index("policyengine_uk/**")
    tests = paths.index("!policyengine_uk/tests/**")
    pin = paths.index("policyengine_uk/tests/certified_dataset.yaml")
    assert model < tests < pin


def part_matrix():
    return jobs()["parts"]["strategy"]["matrix"]


def measure_scripts(job):
    return [step["run"] for step in job["steps"] if MEASURES in step.get("run", "")]


def test_only_the_report_job_writes_household_detail():
    """A measurement writes household-level detail (its private/ directory)
    only for current law. The part jobs measure only the long parts, and only
    the report job measures current law and downloads what other jobs made."""
    assert list(jobs()) == ["commits", "parts", "report"]
    assert {entry["name"] for entry in part_matrix()["part"]} == {
        "counted-once",
        "reforms",
    }
    (part_script,) = measure_scripts(jobs()["parts"])
    assert '--part "$PART"' in part_script
    measure = next(
        step for step in jobs()["parts"]["steps"] if MEASURES in step.get("run", "")
    )
    assert measure["env"]["PART"] == "${{ matrix.part.name }}"
    (report_script,) = measure_scripts(jobs()["report"])
    assert "--part current-law" in report_script
    for name, job in jobs().items():
        downloads = [
            step
            for step in job["steps"]
            if "download-artifact" in str(step.get("uses", ""))
        ]
        if name != "report":
            assert not downloads, name
    (download,) = [
        step
        for step in jobs()["report"]["steps"]
        if "download-artifact" in str(step.get("uses", ""))
    ]
    assert download["with"]["pattern"] == "aggregate-impact-part-*"


def test_part_jobs_upload_only_their_totals():
    uploads = [
        step
        for step in jobs()["parts"]["steps"]
        if "upload-artifact" in str(step.get("uses", ""))
    ]
    (upload,) = uploads
    assert upload["with"]["path"] == "measured/${{ matrix.side }}/result.json"
    assert upload["with"]["name"] == (
        "aggregate-impact-part-${{ matrix.side }}-${{ matrix.part.name }}"
        "-${{ matrix.part.k }}"
    )
    assert upload["with"]["retention-days"] == 1
    assert not [
        step
        for step in jobs()["commits"]["steps"]
        if "upload-artifact" in str(step.get("uses", ""))
    ]


def test_every_job_that_reads_the_dataset_has_the_token():
    token = "${{ secrets.HUGGING_FACE_TOKEN }}"
    measuring = {
        name: [step for step in job["steps"] if MEASURES in step.get("run", "")]
        for name, job in jobs().items()
    }
    assert {name for name, steps in measuring.items() if steps} == {"parts", "report"}
    for name, steps in measuring.items():
        for step in steps:
            assert step["env"]["HUGGING_FACE_TOKEN"] == token, (name, step["name"])
    for name, job in jobs().items():
        for step in job["steps"]:
            if step.get("env", {}).get("HUGGING_FACE_TOKEN"):
                assert step in measuring[name] or step["name"] == "Check data access"


def test_a_run_with_no_data_access_starts_no_part_job(tmp_path):
    from policyengine_uk.tests.code_health.test_aggregate_impact_workflow import (
        run_step,
    )

    for token, measure in (("", "false"), ("not-a-token", "true")):
        process, outputs = run_step(
            "Check data access", tmp_path, HUGGING_FACE_TOKEN=token
        )
        assert process.returncode == 0, process.stdout + process.stderr
        assert outputs == {"measure": measure}
    assert jobs()["commits"]["outputs"]["measure"] == (
        "${{ steps.access.outputs.measure }}"
    )
    assert jobs()["parts"]["if"] == "needs.commits.outputs.measure == 'true'"


def test_every_job_measures_the_commits_the_first_job_chose():
    commits = jobs()["commits"]
    assert commits["outputs"]["base"] == "${{ steps.shas.outputs.base }}"
    assert commits["outputs"]["head"] == "${{ steps.shas.outputs.head }}"
    for name in ("parts", "report"):
        checkouts = {
            step["with"]["path"]: step["with"]["ref"]
            for step in jobs()[name]["steps"]
            if "actions/checkout" in str(step.get("uses", ""))
        }
        assert checkouts["head"] == "${{ needs.commits.outputs.head }}", name
        assert checkouts["base"] == "${{ needs.commits.outputs.base }}", name
    assert jobs()["parts"]["needs"] == "commits"
    assert jobs()["report"]["needs"] == ["commits", "parts"]


def test_the_report_runs_after_a_failed_part_but_not_after_a_cancelled_run():
    """A new push cancels the whole run (concurrency); a failed part is
    reported, as a crash of its side."""
    report = jobs()["report"]
    assert report["if"].startswith("${{ !cancelled() && ")
    assert "always()" not in report["if"]
    assert jobs()["parts"]["strategy"]["fail-fast"] is False
    assert workflow()["concurrency"]["cancel-in-progress"] == (
        "${{ github.event_name == 'pull_request' }}"
    )
    chosen = next(
        step
        for step in report["steps"]
        if step.get("name") == "Check that the commits were chosen"
    )
    assert chosen["env"]["COMMITS"] == "${{ needs.commits.result }}"
    assert report["steps"].index(chosen) == 0


# Stands in for a side's Python in a part job: records where it ran and its
# arguments, writes a result unless told not to, and exits with EXIT_CODE.
PART_STAND_IN = """#!/bin/bash
echo "$PWD" > "$RUNNER_TEMP/directory"
echo "$*" > "$RUNNER_TEMP/arguments"
if [ -z "$NO_RESULT" ]; then
  echo '{}' > "$GITHUB_WORKSPACE/measured/$(basename "$PWD")/result.json"
fi
exit "${EXIT_CODE:-0}"
"""


def run_share(tmp_path, side, **env):
    from policyengine_uk.tests.code_health.test_aggregate_impact_workflow import (
        git,
        run_step,
    )

    (tmp_path / "head" / "policyengine_uk" / "utils" / "aggregate_impact").mkdir(
        parents=True, exist_ok=True
    )
    (tmp_path / "runner_temp").mkdir(exist_ok=True)
    python = tmp_path / side / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True, exist_ok=True)
    python.write_text(PART_STAND_IN)
    python.chmod(0o755)
    git(tmp_path / side, "init", "-q")
    git(tmp_path / side, "commit", "-q", "--allow-empty", "-m", side)
    sha = git(tmp_path / side, "rev-parse", "HEAD")
    process, _ = run_step(
        "Measure the share",
        tmp_path,
        HUGGING_FACE_TOKEN="not-a-token",
        SIDE=side,
        PART="counted-once",
        SHARE="2/5",
        BASE_NAME="main",
        HEAD_NAME="#4000 merged into main",
        GITHUB_WORKSPACE=str(tmp_path),
        RUNNER_TEMP=str(tmp_path / "runner_temp"),
        **env,
    )
    return process, sha


@pytest.mark.parametrize(
    "side, name", [("base", "main"), ("head", "#4000 merged into main")]
)
def test_a_part_job_measures_its_share_of_its_side(tmp_path, side, name):
    """With the commit and name that the report job's current-law
    measurement of the side records, which merge checks."""
    process, sha = run_share(tmp_path, side)

    assert process.returncode == 0, process.stdout + process.stderr
    runner_temp = tmp_path / "runner_temp"
    assert (runner_temp / "directory").read_text().strip() == str(tmp_path / side)
    arguments = (runner_temp / "arguments").read_text().strip()
    workspace = str(tmp_path)
    assert arguments == (
        f"-m pe_uk_aggregate_impact measure --label {side} --part counted-once "
        f"--share 2/5 --pin {workspace}/head/policyengine_uk/tests/certified_dataset.yaml "
        f"--fallback-partition {workspace}/head/policyengine_uk/data/fiscal_partition.yaml "
        f"--git-sha {sha} --git-ref {name} --out {workspace}/measured/{side}"
    )
    assert (runner_temp / "tool" / "pe_uk_aggregate_impact").is_dir()


@pytest.mark.parametrize(
    "env, returncode, no_result",
    [
        ({"EXIT_CODE": "1"}, 1, False),
        ({"EXIT_CODE": "137", "NO_RESULT": "1"}, 137, True),
    ],
)
def test_a_part_job_fails_when_its_measurement_fails(
    tmp_path, env, returncode, no_result
):
    """A crash fails the job, and its recorded result is still uploaded; a
    measurement killed before it wrote one is named."""
    process, _ = run_share(tmp_path, "base", **env)

    assert process.returncode == returncode
    named = "::error::The base counted-once share 2/5 wrote no result." in (
        process.stdout
    )
    assert named == no_result
    assert (tmp_path / "measured" / "base" / "result.json").exists() != no_result
