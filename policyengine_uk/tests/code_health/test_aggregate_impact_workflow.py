"""What the aggregate-impact job compares, and what may leave it.

Comparison base. For a pull request the head is GitHub's merge commit and
the base is that commit's first parent, so the report is exactly what
merging would change. The event's ``pull_request.base.sha`` lags the base
branch once the branch moves on, and a report against it counted main's
newer merges as the pull request's impact (#2516's took in 26 commits from
main). These tests run the workflow's own step scripts on real histories,
with the head fetched as actions/checkout fetches it at the workflow's
fetch depth, and hold the job to:

1. The base is the merge commit's first parent for every shape of history,
   so no commit of the base branch is counted as the pull request's.
2. A head that is not a merge of two commits fails the job with an error
   and sets no base.
3. No step reads ``pull_request.base.sha``, and the base checkout uses the
   base the job chose.
4. A manual dispatch compares the commits it names, as before.

No data access. A Dependabot run cannot read the certified dataset, so it
measures nothing. The comparison still runs, reports the run as skipped and
passes. (It used to fail every Dependabot pull request: the measure step
stopped before it set up the tool the comparison runs.)

Data protection. Only aggregates may leave a runner. The certified dataset
is licensed survey microdata. The measurement keeps household-level detail
for the decile comparison under ``private/``, which only the report job
writes; these tests fail if the workflow could publish it, or could put the
dataset where other workflows can read it. test_aggregate_impact_parts.py
holds the part jobs to the same rule.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest
import yaml
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk.utils.aggregate_impact.measure import (
    HOUSEHOLDS_FILE,
    PRIVATE_DIRECTORY,
    read_result,
    write_result,
)

REPO = Path(__file__).resolve().parents[3]
WORKFLOW = REPO / ".github" / "workflows" / "aggregate-impact.yaml"

if not WORKFLOW.exists():
    pytest.skip(
        "the .github folder is not part of an installed package",
        allow_module_level=True,
    )
ALLOWED_UPLOAD_PATHS = {"report"}
# The report job's step that measures current law on both sides.
MEASURE = "Measure current law on base and head"


def steps():
    workflow = yaml.safe_load(WORKFLOW.read_text())
    return [step for job in workflow["jobs"].values() for step in job["steps"]]


def test_only_the_aggregate_report_is_uploaded():
    """The report job uploads only the report. Each part job uploads its
    own result.json (test_aggregate_impact_parts.py), and no other job
    uploads anything."""
    jobs = yaml.safe_load(WORKFLOW.read_text())["jobs"]
    uploads = {
        name: [s for s in job["steps"] if "upload-artifact" in str(s.get("uses", ""))]
        for name, job in jobs.items()
    }
    assert uploads["report"], "the report should be uploaded"
    for step in uploads["report"]:
        paths = {p.strip() for p in str(step["with"]["path"]).splitlines() if p.strip()}
        assert paths <= ALLOWED_UPLOAD_PATHS, paths
    assert {name for name, found in uploads.items() if found} == {"parts", "report"}


def test_the_dataset_is_never_cached():
    for step in steps():
        assert "actions/cache" not in str(step.get("uses", "")), step.get("name")


def test_nothing_private_is_copied_into_the_report():
    text = WORKFLOW.read_text()
    copies = [
        line.strip() for line in text.splitlines() if line.strip().startswith("cp ")
    ]
    for line in copies:
        if "report/" in line:
            assert line.split()[1].endswith("result.json"), line
    assert f"{PRIVATE_DIRECTORY}/" not in "\n".join(copies)
    assert HOUSEHOLDS_FILE not in "\n".join(copies)


def test_the_job_runs_both_sides_itself():
    """The report job measures current law for both sides itself, so that
    household detail never has to travel between jobs as an artifact. It
    downloads only the part jobs' totals."""
    jobs = yaml.safe_load(WORKFLOW.read_text())["jobs"]
    assert list(jobs) == ["commits", "parts", "report"]
    measure = step_named(MEASURE)
    assert measure in jobs["report"]["steps"]
    assert "(measure base " in measure["run"] and "(measure head " in measure["run"]
    downloads = [s for s in steps() if "download-artifact" in str(s.get("uses", ""))]
    assert [s["with"]["pattern"] for s in downloads] == ["aggregate-impact-part-*"]
    assert all(s in jobs["report"]["steps"] for s in downloads)


def test_household_detail_is_written_only_under_private(tmp_path):
    households = {
        "2026": {
            "household_id": np.arange(5),
            "household_weight": np.ones(5),
            "household_count_people": np.ones(5),
            "decile": np.arange(5),
            "income": np.linspace(1, 2, 5),
        }
    }
    write_result(tmp_path, {"status": "ok", "metrics": []}, households)
    top_level = sorted(p.name for p in tmp_path.iterdir())
    assert top_level == [PRIVATE_DIRECTORY, "result.json"]
    assert (tmp_path / PRIVATE_DIRECTORY / HOUSEHOLDS_FILE).exists()
    result, loaded = read_result(tmp_path)
    assert json.loads((tmp_path / "result.json").read_text()) == result
    assert np.array_equal(loaded["2026"]["income"], households["2026"]["income"])


def test_a_failed_run_always_replaces_an_earlier_comment():
    """Even a run that failed before the comparison posts a failing comment."""
    post = next(s for s in steps() if s.get("name", "").startswith("Post or update"))
    assert post["if"] == "always() && github.event_name == 'pull_request'"
    assert "if [ ! -s report/comment.md ]" in post["run"]
    assert "FAIL" in post["run"]


# The comparison base.

GIT_ENV = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
}
SHA = "0123456789abcdef0123456789abcdef01234567"


def step_named(name):
    return next(s for s in steps() if s.get("name") == name)


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        env=GIT_ENV,
    ).stdout.strip()


def run_step(name, workspace, **env):
    """Run a step's script in ``workspace`` as Actions runs it.

    Each variable in the step's ``env`` is set, empty unless given, as an
    expression with no value is. Returns the process and the outputs the
    step wrote to ``GITHUB_OUTPUT``.
    """
    step = step_named(name)
    outputs = Path(workspace) / "github_output"
    outputs.write_text("")
    variables = {key: "" for key in step.get("env", {})}
    variables.update(env)
    process = subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]],
        cwd=workspace,
        env={**GIT_ENV, **variables, "GITHUB_OUTPUT": str(outputs)},
        capture_output=True,
        text=True,
    )
    written = dict(line.split("=", 1) for line in outputs.read_text().splitlines())
    return process, written


class Origin:
    """A repository on GitHub's side, holding commits made directly."""

    def __init__(self, path):
        path.mkdir(parents=True)
        git(path, "init", "-q")
        # actions/checkout fetches the head by its SHA.
        git(path, "config", "uploadpack.allowAnySHA1InWant", "true")
        self.path = path
        self.tree = git(path, "write-tree")
        self.made = 0

    def commit(self, *parents):
        self.made += 1
        flags = [flag for parent in parents for flag in ("-p", parent)]
        return git(
            self.path, "commit-tree", self.tree, *flags, "-m", f"commit {self.made}"
        )

    def attributed(self, base, head):
        """The commits a comparison of ``base`` with ``head`` counts."""
        return set(git(self.path, "rev-list", f"{base}..{head}").split())


def check_out_the_head(workspace, origin, sha):
    """Fetch ``sha`` into ``workspace/head`` as the workflow's checkout does."""
    depth = step_named("Check out the head")["with"].get("fetch-depth", 1)
    head = Path(workspace) / "head"
    head.mkdir(parents=True)
    git(head, "init", "-q")
    git(head, "fetch", "-q", "--no-tags", f"--depth={depth}", origin.path.as_uri(), sha)
    git(head, "checkout", "-q", "--detach", sha)


def choose_the_base(workspace, origin, merge):
    check_out_the_head(workspace, origin, merge)
    return run_step("Choose the base", workspace, EVENT="pull_request")


def test_a_pull_request_is_compared_with_its_merge_commits_first_parent(tmp_path):
    origin = Origin(tmp_path / "origin")
    # The pull request branches from main at `forked`. The event's
    # pull_request.base.sha can still name it after main has moved on.
    forked = origin.commit(origin.commit())
    change = origin.commit(forked)
    # Main moves on: two later merges.
    tip = origin.commit(origin.commit(forked))
    # GitHub's merge commit for the run: main's tip, then the pull request.
    merge = origin.commit(tip, change)

    process, outputs = choose_the_base(tmp_path / "runner", origin, merge)

    assert process.returncode == 0, process.stdout + process.stderr
    assert outputs == {"sha": tip}
    assert origin.attributed(outputs["sha"], merge) == {merge, change}
    # Against `forked`, main's two later merges counted as the pull request's.
    assert len(origin.attributed(forked, merge) - {merge, change}) == 2


@pytest.mark.parametrize("parents", [0, 1, 3])
def test_a_head_that_does_not_merge_two_commits_has_no_base(tmp_path, parents):
    origin = Origin(tmp_path / "origin")
    head = origin.commit(*[origin.commit() for _ in range(parents)])

    process, outputs = choose_the_base(tmp_path / "runner", origin, head)

    assert process.returncode != 0
    assert f"::error::The head {head} has {parents} parents, not 2" in process.stdout
    assert outputs == {}


def test_the_events_base_sha_is_not_the_comparison_base():
    expressions = re.findall(r"\$\{\{(.*?)\}\}", WORKFLOW.read_text(), re.DOTALL)
    assert expressions
    assert not [e for e in expressions if "pull_request.base.sha" in e]
    names = [s.get("name") for s in steps()]
    order = [
        names.index("Choose the commits"),
        names.index("Check out the head"),
        names.index("Choose the base"),
        names.index("Check out the base"),
    ]
    assert order == sorted(order)
    head = step_named("Check out the head")["with"]
    assert head["ref"] == "${{ steps.commits.outputs.head }}"
    choose = step_named("Choose the base")
    assert choose["id"] == "base"
    assert choose["env"]["BASE"] == "${{ steps.commits.outputs.base }}"
    assert step_named("Check out the base")["with"]["ref"] == (
        "${{ steps.base.outputs.sha }}"
    )


def test_a_pull_request_head_is_its_merge_commit(tmp_path):
    process, outputs = run_step(
        "Choose the commits",
        tmp_path,
        EVENT="pull_request",
        GITHUB_SHA=SHA,
        PR_BASE_REF="main",
        PR_NUMBER="2516",
    )
    assert process.returncode == 0, process.stdout + process.stderr
    assert outputs == {
        "base": "",
        "head": SHA,
        "base_name": "main",
        "head_name": "#2516 merged into main",
    }


@pytest.mark.parametrize(
    "inputs, expected",
    [
        (
            {},
            {"base": "main", "head": SHA, "base_name": "main", "head_name": "dev"},
        ),
        (
            {"INPUT_BASE": "2.139.0", "INPUT_HEAD": "fix"},
            {
                "base": "2.139.0",
                "head": "fix",
                "base_name": "2.139.0",
                "head_name": "fix",
            },
        ),
    ],
)
def test_a_dispatch_compares_the_commits_it_names(tmp_path, inputs, expected):
    process, outputs = run_step(
        "Choose the commits",
        tmp_path,
        EVENT="workflow_dispatch",
        GITHUB_SHA=SHA,
        GITHUB_REF_NAME="dev",
        **inputs,
    )
    assert process.returncode == 0, process.stdout + process.stderr
    assert outputs == expected
    # The base passes through, with no head to read it from.
    process, outputs = run_step(
        "Choose the base", tmp_path, EVENT="workflow_dispatch", BASE=expected["base"]
    )
    assert process.returncode == 0, process.stdout + process.stderr
    assert outputs == {"sha": expected["base"]}


@settings(
    max_examples=25,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(
    before=st.integers(0, 2),
    events=st.lists(st.sampled_from(["main", "pull request", "update"]), max_size=8),
)
def test_no_commit_of_the_base_branch_counts_as_the_pull_requests(before, events):
    """Invariant 1, for any history: main's commits before and after the
    fork, the pull request's commits, and merges of main into the pull
    request ("Update branch")."""
    with tempfile.TemporaryDirectory() as directory:
        origin = Origin(Path(directory) / "origin")
        main = origin.commit()
        for _ in range(before):
            main = origin.commit(main)
        pull_request = origin.commit(main)
        own = {pull_request}
        merged = main
        for event in events:
            if event == "main":
                main = origin.commit(main)
            elif event == "pull request":
                pull_request = origin.commit(pull_request)
                own.add(pull_request)
            elif main != merged:
                pull_request = origin.commit(pull_request, main)
                own.add(pull_request)
                merged = main
        merge = origin.commit(main, pull_request)

        process, outputs = choose_the_base(Path(directory) / "runner", origin, merge)

        assert process.returncode == 0, process.stdout + process.stderr
        assert outputs == {"sha": main}
        assert origin.attributed(outputs["sha"], merge) == own | {merge}


# Runs with no data access.


def test_a_dependabot_run_is_reported_as_skipped_and_passes(tmp_path):
    """Dependabot gets no secrets, so nothing is measured, and the job passes.

    Runs the data access check, which starts no part job, then the report
    job's measure, combine and compare steps as a Dependabot run does, with
    the head's own tool and a Python that can import its dependencies.
    """
    access, outputs = run_step("Check data access", tmp_path, ACTOR="dependabot[bot]")
    assert access.returncode == 0, access.stdout + access.stderr
    assert outputs == {"measure": "false"}
    parts = yaml.safe_load(WORKFLOW.read_text())["jobs"]["parts"]
    assert parts["if"] == "needs.commits.outputs.measure == 'true'"

    head = tmp_path / "head"
    shutil.copytree(
        REPO / "policyengine_uk" / "utils" / "aggregate_impact",
        head / "policyengine_uk" / "utils" / "aggregate_impact",
    )
    python = head / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    python.chmod(0o755)
    (tmp_path / "runner_temp").mkdir()
    runner = {
        "RUNNER_TEMP": str(tmp_path / "runner_temp"),
        "GITHUB_STEP_SUMMARY": str(tmp_path / "step_summary.md"),
        "GITHUB_SERVER_URL": "https://github.com",
        "GITHUB_REPOSITORY": "PolicyEngine/policyengine-uk",
        "GITHUB_RUN_ID": "1",
    }

    measured, _ = run_step(MEASURE, tmp_path, ACTOR="dependabot[bot]", **runner)
    assert measured.returncode == 0, measured.stdout + measured.stderr
    assert "Dependabot runs have no data access" in measured.stdout

    # No part job ran, so there is nothing to combine, and the skipped head
    # stays as the measure step wrote it.
    skipped = (tmp_path / "measured" / "head" / "result.json").read_text()
    combined, _ = run_step(
        "Combine each side's parts",
        tmp_path,
        GITHUB_WORKSPACE=str(tmp_path),
        **runner,
    )
    assert combined.returncode == 0, combined.stdout + combined.stderr
    assert (tmp_path / "measured" / "head" / "result.json").read_text() == skipped

    compared, outputs = run_step("Compare base with head", tmp_path, **runner)
    assert compared.returncode == 0, compared.stdout + compared.stderr
    assert outputs["status"] == "0", compared.stdout + compared.stderr
    comment = (tmp_path / "report" / "comment.md").read_text()
    assert "## Aggregate impact on certified data: skipped" in comment
    assert step_named("Fail on a structural failure")["if"] == (
        "steps.compare.outputs.status != '0'"
    )


def test_only_dependabot_may_skip_a_run_with_no_data_access(tmp_path):
    """Any other run with no token fails the job instead of skipping."""
    shutil.copytree(
        REPO / "policyengine_uk" / "utils" / "aggregate_impact",
        tmp_path / "head" / "policyengine_uk" / "utils" / "aggregate_impact",
    )
    (tmp_path / "runner_temp").mkdir()
    measured, _ = run_step(
        MEASURE,
        tmp_path,
        ACTOR="a-maintainer",
        RUNNER_TEMP=str(tmp_path / "runner_temp"),
    )
    assert measured.returncode != 0
    assert "::error::HUGGING_FACE_TOKEN is not available" in measured.stdout
    assert not (tmp_path / "measured" / "head" / "result.json").exists()


# Stands in for a side's Python. Each side waits for the other to start, so
# two sides measured one after the other never both finish. A side listed in
# KILLED_ONCE kills itself the first time, as the kernel does when memory runs
# out, and leaves no result.
STAND_IN = """#!/bin/bash
side=$(basename "$PWD")
[ "$side" = base ] && other=head || other=base
echo "$side" >> "$RUNNER_TEMP/starts"
echo "$*" >> "$RUNNER_TEMP/arguments"
for _ in $(seq 100); do
  grep -q "$other" "$RUNNER_TEMP/starts" && break
  sleep 0.1
done
grep -q "$other" "$RUNNER_TEMP/starts" || exit 1
case " $KILLED_ONCE " in *" $side "*)
  [ "$(grep -c "$side" "$RUNNER_TEMP/starts")" = 1 ] && kill -9 $$
esac
echo "{}" > "$GITHUB_WORKSPACE/measured/$side/result.json"
"""


@pytest.mark.parametrize("killed", ["", "base", "head", "base head"])
def test_both_sides_run_at_once_and_a_killed_one_runs_again(tmp_path, killed):
    (tmp_path / "head" / "policyengine_uk" / "utils" / "aggregate_impact").mkdir(
        parents=True
    )
    (tmp_path / "runner_temp").mkdir()
    for side in ("base", "head"):
        python = tmp_path / side / ".venv" / "bin" / "python"
        python.parent.mkdir(parents=True)
        python.write_text(STAND_IN)
        python.chmod(0o755)
        git(tmp_path / side, "init", "-q")
        git(tmp_path / side, "commit", "-q", "--allow-empty", "-m", side)

    measured, _ = run_step(
        MEASURE,
        tmp_path,
        HUGGING_FACE_TOKEN="not-a-token",
        GITHUB_WORKSPACE=str(tmp_path),
        RUNNER_TEMP=str(tmp_path / "runner_temp"),
        KILLED_ONCE=killed,
    )

    assert measured.returncode == 0, measured.stdout + measured.stderr
    starts = (tmp_path / "runner_temp" / "starts").read_text().split()
    assert sorted(starts[:2]) == ["base", "head"]
    assert starts[2:] == killed.split()
    # Each run, the first or again, measures current law only.
    arguments = (tmp_path / "runner_temp" / "arguments").read_text().splitlines()
    assert len(arguments) == len(starts)
    assert all(
        "measure " in line and "--part current-law" in line for line in arguments
    )
    for side in ("base", "head"):
        assert (tmp_path / "measured" / side / "result.json").exists()
        warned = f"The {side} measurement was killed" in measured.stdout
        assert warned == (side in killed.split())


# Swap, memory watchdog and time limit (#3173).


def test_timeout_covers_parallel_plus_single_side_fallback_under_github_limit():
    """The report job measures only current law: seven years of about 40
    seconds on the slower runners, so about 10 min with both sides at once
    and swapping, ~5 min to measure a killed side again alone, and ~15 min
    for setup, combining, comparing and uploading = 30 min (it took 4 to 6
    min in December 2026's timed runs). A part job measures one share of
    one side: there, the slowest of five shares of consecutive components
    took 58 min; six shares that each take every sixth component bring
    that to about 27 min (42 allowed for), plus ~10 min of setup. Both stay
    well below GitHub-hosted runners' 360-min cap."""
    jobs = yaml.safe_load(WORKFLOW.read_text())["jobs"]
    assert 10 + 5 + 15 <= jobs["report"]["timeout-minutes"] < 360
    assert 42 + 10 <= jobs["parts"]["timeout-minutes"] < 360


def test_workflow_never_sets_test_override_env_vars():
    """Stand-in env vars exist only for tests; the job must default to /proc."""
    text = WORKFLOW.read_text()
    workflow = yaml.safe_load(text)
    env_keys = set(workflow.get("env", {}))
    for job in workflow["jobs"].values():
        env_keys |= set(job.get("env", {}))
        for step in job["steps"]:
            env_keys |= set(step.get("env", {}))
    assert not [k for k in env_keys if k.startswith("AGGREGATE_IMPACT_")], env_keys
    assert "GITHUB_ENV" not in text
    measure_script = step_named(MEASURE)["run"]
    assert "${AGGREGATE_IMPACT_PROC_DIR:-/proc}" in measure_script
    assert "${AGGREGATE_IMPACT_WATCHDOG_INTERVAL:-2}" in measure_script
    assert "${AGGREGATE_IMPACT_WATCHDOG_MIN_KIB:-2097152}" in measure_script
    swap_script = step_named("Add swap space")["run"]
    assert "${AGGREGATE_IMPACT_SWAPFILE:-/swapfile-aggregate-impact}" in swap_script


def _setup_measure_workspace(tmp_path, stand_in_script):
    (tmp_path / "head" / "policyengine_uk" / "utils" / "aggregate_impact").mkdir(
        parents=True
    )
    (tmp_path / "runner_temp").mkdir()
    for side in ("base", "head"):
        python = tmp_path / side / ".venv" / "bin" / "python"
        python.parent.mkdir(parents=True)
        python.write_text(stand_in_script)
        python.chmod(0o755)
        git(tmp_path / side, "init", "-q")
        git(tmp_path / side, "commit", "-q", "--allow-empty", "-m", side)


WATCHDOG_STAND_IN = """#!/bin/bash
set -e
side=$(basename "$PWD")
[ "$side" = base ] && other=head || other=base
echo "$side" >> "$RUNNER_TEMP/starts"
run_num=$(grep -c "^$side$" "$RUNNER_TEMP/starts")

if [ "$run_num" = 1 ]; then
  if [ "$side" = base ] && [ -n "$BASE_RSS_KIB" ]; then
    mkdir -p "$AGGREGATE_IMPACT_PROC_DIR/$$"
    printf 'State:\\tR (running)\\nVmRSS:\\t%s kB\\n' "$BASE_RSS_KIB" > "$AGGREGATE_IMPACT_PROC_DIR/$$/status"
  elif [ "$side" = head ] && [ -n "$HEAD_RSS_KIB" ]; then
    mkdir -p "$AGGREGATE_IMPACT_PROC_DIR/$$"
    printf 'State:\\tR (running)\\nVmRSS:\\t%s kB\\n' "$HEAD_RSS_KIB" > "$AGGREGATE_IMPACT_PROC_DIR/$$/status"
  fi
  echo "$$" > "$RUNNER_TEMP/${side}.pid"
  for _ in $(seq 200); do
    [ -f "$RUNNER_TEMP/${other}.pid" ] && break
    sleep 0.05
  done
  other_pid=$(cat "$RUNNER_TEMP/${other}.pid")
  if [ "$DROP_MEMORY" = "1" ]; then
    if [ "$side" = head ]; then
      printf 'MemAvailable:   524288 kB\\nSwapFree:       524288 kB\\n' > "$AGGREGATE_IMPACT_PROC_DIR/meminfo.tmp"
      mv "$AGGREGATE_IMPACT_PROC_DIR/meminfo.tmp" "$AGGREGATE_IMPACT_PROC_DIR/meminfo"
    fi
    # Wait for the watchdog to stop the heavier side; if we survive, keep
    # running briefly while memory is still low to verify we are not killed.
    for _ in $(seq 200); do
      kill -0 "$other_pid" 2>/dev/null || break
      sleep 0.05
    done
    sleep 0.25
  else
    # Plenty of memory: hold long enough for several watchdog polls.
    sleep 0.25
  fi
else
  # Solo fallback run: memory is still low; verify the watchdog does not run.
  sleep 0.25
fi
printf '{"run": %s, "side": "%s"}\\n' "$run_num" "$side" > "$GITHUB_WORKSPACE/measured/$side/result.json"
"""


def test_watchdog_kills_nothing_when_memory_is_plentiful(tmp_path):
    _setup_measure_workspace(tmp_path, WATCHDOG_STAND_IN)
    proc_dir = tmp_path / "proc"
    proc_dir.mkdir()
    (proc_dir / "meminfo").write_text(
        "MemAvailable:   8388608 kB\nSwapFree:       4194304 kB\n"
    )

    measured, _ = run_step(
        MEASURE,
        tmp_path,
        HUGGING_FACE_TOKEN="not-a-token",
        GITHUB_WORKSPACE=str(tmp_path),
        RUNNER_TEMP=str(tmp_path / "runner_temp"),
        AGGREGATE_IMPACT_PROC_DIR=str(proc_dir),
        AGGREGATE_IMPACT_WATCHDOG_INTERVAL="0.05",
        BASE_RSS_KIB="7000000",
        HEAD_RSS_KIB="8000000",
        DROP_MEMORY="0",
    )

    assert measured.returncode == 0, measured.stdout + measured.stderr
    starts = (tmp_path / "runner_temp" / "starts").read_text().split()
    assert sorted(starts) == ["base", "head"]
    assert "Low runner memory" not in measured.stdout
    assert "was killed" not in measured.stdout
    for side in ("base", "head"):
        assert json.loads(
            (tmp_path / "measured" / side / "result.json").read_text()
        ) == {"run": 1, "side": side}


@pytest.mark.parametrize(
    "base_rss, head_rss, expected_victim",
    [
        ("9000000", "6000000", "base"),
        ("6000000", "9000000", "head"),
        ("", "", "head"),
    ],
)
def test_watchdog_kills_one_side_on_low_memory_and_never_kills_survivor_or_fallback(
    tmp_path, base_rss, head_rss, expected_victim
):
    _setup_measure_workspace(tmp_path, WATCHDOG_STAND_IN)
    proc_dir = tmp_path / "proc"
    proc_dir.mkdir()
    # Start plentiful so both sides launch and write their status files first.
    (proc_dir / "meminfo").write_text(
        "MemAvailable:   8388608 kB\nSwapFree:       4194304 kB\n"
    )

    measured, _ = run_step(
        MEASURE,
        tmp_path,
        HUGGING_FACE_TOKEN="not-a-token",
        GITHUB_WORKSPACE=str(tmp_path),
        RUNNER_TEMP=str(tmp_path / "runner_temp"),
        AGGREGATE_IMPACT_PROC_DIR=str(proc_dir),
        AGGREGATE_IMPACT_WATCHDOG_INTERVAL="0.05",
        BASE_RSS_KIB=base_rss,
        HEAD_RSS_KIB=head_rss,
        DROP_MEMORY="1",
    )

    assert measured.returncode == 0, measured.stdout + measured.stderr
    survivor = "head" if expected_victim == "base" else "base"
    starts = (tmp_path / "runner_temp" / "starts").read_text().split()
    assert sorted(starts[:2]) == ["base", "head"]
    assert starts[2:] == [expected_victim]

    # Watchdog warned once with the victim name and memory figures.
    watchdog_warnings = [
        line
        for line in measured.stdout.splitlines()
        if line.startswith("::warning::Low runner memory")
    ]
    assert len(watchdog_warnings) == 1, measured.stdout
    assert f"stopping {expected_victim} (" in watchdog_warnings[0]
    assert "MemAvailable=524288 KiB" in watchdog_warnings[0]
    assert "SwapFree=524288 KiB" in watchdog_warnings[0]
    assert f"The {expected_victim} measurement was killed" in measured.stdout
    assert f"The {survivor} measurement was killed" not in measured.stdout

    # Survivor finished in run 1; victim finished cleanly in fallback run 2,
    # even though meminfo stayed below threshold throughout both.
    assert json.loads(
        (tmp_path / "measured" / survivor / "result.json").read_text()
    ) == {"run": 1, "side": survivor}
    assert json.loads(
        (tmp_path / "measured" / expected_victim / "result.json").read_text()
    ) == {"run": 2, "side": expected_victim}


def _write_fake_bin(bin_dir, name, body):
    script = bin_dir / name
    script.write_text(f"#!/bin/bash\n{body}\n")
    script.chmod(0o755)


@pytest.mark.parametrize("failing", ["sudo", "mkswap", "swapon"])
def test_swap_step_warns_and_exits_zero_when_commands_fail(tmp_path, failing):
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    _write_fake_bin(
        fake_bin,
        "df",
        'if [ "$1" = "-Pm" ]; then printf "Filesystem 1024-blocks Used Available Capacity Mounted\\n/dev/root 50000 10000 20000 25%% /\\n"; else echo "20G free"; fi',
    )
    _write_fake_bin(fake_bin, "free", 'echo "Mem: 16Gi total"')
    if failing == "sudo":
        _write_fake_bin(fake_bin, "sudo", "exit 1")
    else:
        _write_fake_bin(fake_bin, "sudo", '[ "$1" = "-n" ] && shift; exec "$@"')
        _write_fake_bin(fake_bin, "install", 'touch "${@: -1}"')
        _write_fake_bin(fake_bin, "fallocate", "exit 0")
        _write_fake_bin(fake_bin, "dd", "exit 0")
        _write_fake_bin(fake_bin, "chmod", "exit 0")
        _write_fake_bin(
            fake_bin, "mkswap", "exit 1" if failing == "mkswap" else "exit 0"
        )
        _write_fake_bin(
            fake_bin, "swapon", "exit 1" if failing == "swapon" else "exit 0"
        )

    swapfile = tmp_path / "swapfile"
    process, _ = run_step(
        "Add swap space",
        tmp_path,
        PATH=f"{fake_bin}:{os.environ['PATH']}",
        AGGREGATE_IMPACT_SWAPFILE=str(swapfile),
    )

    assert process.returncode == 0, process.stdout + process.stderr
    assert "::warning::" in process.stdout
    assert "Before adding swap:" in process.stdout
    assert "After adding swap:" in process.stdout
    assert not swapfile.exists()


def test_swap_step_sizes_swap_from_free_disk_and_creates_root_only_file(tmp_path):
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    log = tmp_path / "calls.log"
    _write_fake_bin(
        fake_bin,
        "df",
        'if [ "$1" = "-Pm" ]; then printf "Filesystem 1024-blocks Used Available Capacity Mounted\\n/dev/root 50000 39000 11144 78%% /\\n"; else echo "11G free"; fi',
    )
    _write_fake_bin(fake_bin, "free", 'echo "Mem: 16Gi total"')
    _write_fake_bin(
        fake_bin,
        "sudo",
        f'echo "sudo $*" >> "{log}"; [ "$1" = "-n" ] && shift; exec "$@"',
    )
    for tool in ("install", "fallocate", "dd", "chmod", "mkswap", "swapon"):
        _write_fake_bin(fake_bin, tool, "exit 0")

    swapfile = tmp_path / "swapfile"
    process, _ = run_step(
        "Add swap space",
        tmp_path,
        PATH=f"{fake_bin}:{os.environ['PATH']}",
        AGGREGATE_IMPACT_SWAPFILE=str(swapfile),
    )

    assert process.returncode == 0, process.stdout + process.stderr
    assert "::warning::" not in process.stdout
    # 11144 MiB free minus 6144 MiB reserve = 5000 MiB (under 8192 MiB cap).
    assert "Added 5000 MiB swapfile" in process.stdout
    calls = log.read_text().splitlines()
    assert calls[0] == f"sudo -n install -m 600 -o root -g root /dev/null {swapfile}"
    assert calls[1] == f"sudo -n fallocate -l 5000M {swapfile}"
    assert f"sudo -n chmod 600 {swapfile}" in calls
    assert f"sudo -n mkswap {swapfile}" in calls
    assert f"sudo -n swapon {swapfile}" in calls


def test_swap_step_falls_back_to_dd_when_fallocate_fails(tmp_path):
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    log = tmp_path / "calls.log"
    _write_fake_bin(
        fake_bin,
        "df",
        'if [ "$1" = "-Pm" ]; then printf "Filesystem 1024-blocks Used Available Capacity Mounted\\n/dev/root 50000 20000 30000 40%% /\\n"; else echo "30G free"; fi',
    )
    _write_fake_bin(fake_bin, "free", 'echo "Mem: 16Gi total"')
    _write_fake_bin(fake_bin, "sudo", f'echo "sudo $*" >> "{log}"; shift; exec "$@"')
    _write_fake_bin(fake_bin, "fallocate", "exit 1")
    for tool in ("install", "dd", "chmod", "mkswap", "swapon"):
        _write_fake_bin(fake_bin, tool, "exit 0")

    swapfile = tmp_path / "swapfile"
    process, _ = run_step(
        "Add swap space",
        tmp_path,
        PATH=f"{fake_bin}:{os.environ['PATH']}",
        AGGREGATE_IMPACT_SWAPFILE=str(swapfile),
    )

    assert process.returncode == 0, process.stdout + process.stderr
    assert "::warning::" not in process.stdout
    # 30000 - 6144 = 23856 MiB, capped at 8192 MiB.
    assert "Added 8192 MiB swapfile" in process.stdout
    calls = log.read_text().splitlines()
    assert (
        f"sudo -n dd if=/dev/zero of={swapfile} bs=1M count=8192 status=none" in calls
    )


def test_swap_step_warns_and_exits_zero_when_df_fails(tmp_path):
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    _write_fake_bin(fake_bin, "df", "exit 1")
    _write_fake_bin(fake_bin, "free", 'echo "Mem: 16Gi total"')

    process, _ = run_step(
        "Add swap space",
        tmp_path,
        PATH=f"{fake_bin}:{os.environ['PATH']}",
        AGGREGATE_IMPACT_SWAPFILE=str(tmp_path / "swapfile"),
    )

    assert process.returncode == 0, process.stdout + process.stderr
    assert "::warning::Could not determine free disk space" in process.stdout


def test_swap_step_skips_with_warning_when_free_disk_is_below_reserve(tmp_path):
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    sudo_called = tmp_path / "sudo_called"
    _write_fake_bin(
        fake_bin,
        "df",
        'if [ "$1" = "-Pm" ]; then printf "Filesystem 1024-blocks Used Available Capacity Mounted\\n/dev/root 50000 45000 5000 90%% /\\n"; else echo "5G free"; fi',
    )
    _write_fake_bin(fake_bin, "free", 'echo "Mem: 16Gi total"')
    _write_fake_bin(fake_bin, "sudo", f'touch "{sudo_called}"; exit 0')

    process, _ = run_step(
        "Add swap space",
        tmp_path,
        PATH=f"{fake_bin}:{os.environ['PATH']}",
        AGGREGATE_IMPACT_SWAPFILE=str(tmp_path / "swapfile"),
    )

    assert process.returncode == 0, process.stdout + process.stderr
    assert "::warning::Only 5000 MiB free on /" in process.stdout
    assert not sudo_called.exists()
