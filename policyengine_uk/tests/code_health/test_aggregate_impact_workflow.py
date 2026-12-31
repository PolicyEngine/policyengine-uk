"""What the two measuring jobs compare and what may reach the report job.

Comparison base. For a pull request the head is GitHub's merge commit and
the base is that commit's first parent, so the report is exactly what
merging would change. The event's ``pull_request.base.sha`` lags the base
branch once the branch moves on, and a report against it counted main's
newer merges as the pull request's impact (#2516's took in 26 commits from
main). These tests run the workflow's own step scripts on real histories,
with the head fetched as actions/checkout fetches it at the workflow's
fetch depth, and hold both measuring jobs to these rules.

1. The base is the merge commit's first parent for every shape of history,
   so no commit of the base branch is counted as the pull request's.
2. A head that is not a merge of two commits fails the job with an error
   and sets no base.
3. No step reads ``pull_request.base.sha``, and the base checkout uses the
   base the job chose.
4. A manual dispatch compares the commits it names, as before.

No data access. A Dependabot run cannot read the certified dataset, so it
measures nothing. The comparison still runs, reports the run as skipped and
passes. Either missing part fails the report, even after a timeout.

Data protection. Only the model runner matches households. It deletes
``private/`` before uploading the public decile rows and both results.
The reforms runner sends only the two results. The report runner alone
downloads them and can write a comment. It has no survey token.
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

from policyengine_uk.utils.aggregate_impact import TOOL_SCHEMA
from policyengine_uk.utils.aggregate_impact.compare import REQUIRED_CHECKS
from policyengine_uk.utils.aggregate_impact.measure import (
    HOUSEHOLDS_FILE,
    PRIVATE_DIRECTORY,
    Recorder,
    read_result,
    share_items,
    write_result,
)
from policyengine_uk.utils.aggregate_impact.partition import (
    default_partition_path,
    load_partition,
)
from policyengine_uk.utils.aggregate_impact.reforms import load_reforms

REPO = Path(__file__).resolve().parents[3]
WORKFLOW = REPO / ".github" / "workflows" / "aggregate-impact.yaml"

if not WORKFLOW.exists():
    pytest.skip(
        "the .github folder is not part of an installed package",
        allow_module_level=True,
    )
PARTS = ("model", "reforms")
SHARES = {"model": 6, "reforms": 5}
RUN_CONDITION = (
    "github.event_name != 'pull_request' || "
    "(!github.event.pull_request.draft && "
    "github.event.pull_request.head.repo.full_name == github.repository)"
)


def steps(job=None):
    jobs = yaml.safe_load(WORKFLOW.read_text())["jobs"]
    if job:
        return jobs[job]["steps"]
    return [step for job in jobs.values() for step in job["steps"]]


def test_only_the_staged_aggregates_and_report_are_uploaded():
    for job, name, path in (
        (
            "measure",
            "aggregate-impact-${{ matrix.part.name }}-${{ matrix.part.k }}",
            "transfer",
        ),
        ("report", "aggregate-impact-report", "report"),
    ):
        [upload] = [s for s in steps(job) if "upload-artifact" in s.get("uses", "")]
        assert upload["uses"].startswith("actions/upload-artifact@")
        assert upload["with"]["name"] == name
        assert upload["with"]["path"] == path
        assert not upload["with"].get("include-hidden-files")
    assert not [s for s in steps("measure") if "download-artifact" in s.get("uses", "")]
    downloads = [s for s in steps("report") if "download-artifact" in s.get("uses", "")]
    assert [s["with"] for s in downloads] == [
        {"pattern": f"aggregate-impact-{part}-*", "path": "parts"} for part in PARTS
    ]
    for step in downloads:
        assert step["uses"].startswith("actions/download-artifact@")
        assert step["continue-on-error"] is True


def test_the_dataset_is_never_cached():
    for step in steps():
        assert "actions/cache" not in str(step.get("uses", "")), step.get("name")
        if "setup-uv" in step.get("uses", ""):
            assert step["with"]["enable-cache"] is False


def test_nothing_private_is_copied_into_the_report():
    text = WORKFLOW.read_text()
    copies = [
        line.strip() for line in text.splitlines() if line.strip().startswith("cp ")
    ]
    assert copies == [
        'cp -R head/policyengine_uk/utils/aggregate_impact "$tool/pe_uk_aggregate_impact"',
        "cp measured/base/result.json transfer/base/result.json",
        "cp measured/head/result.json transfer/head/result.json",
        "cp deciles.json transfer/deciles.json",
        'cp -R head/policyengine_uk/utils/aggregate_impact "$RUNNER_TEMP/tool/pe_uk_aggregate_impact"',
    ]
    assert f"{PRIVATE_DIRECTORY}/" not in "\n".join(copies)
    assert HOUSEHOLDS_FILE not in "\n".join(copies)
    for step in steps():
        if step.get("name") != "Delete household detail":
            assert PRIVATE_DIRECTORY not in step.get("run", "")
            assert HOUSEHOLDS_FILE not in step.get("run", "")
    first_model_share = "matrix.part.name == 'model' && matrix.part.k == 1"
    assert step_named("Compare deciles")["if"] == first_model_share
    assert step_named("Stage aggregates")["env"] == {
        "DECILES": f"${{{{ {first_model_share} }}}}"
    }
    # Every share deletes it, although only the first model share writes it.
    cleanup = step_named("Delete household detail")
    assert cleanup["if"] == "always()"
    assert cleanup["run"] == "rm -rf measured/base/private measured/head/private"
    names = [s["name"] for s in steps("measure")]
    assert names[-5:] == [
        "Measure base and head",
        "Compare deciles",
        "Delete household detail",
        "Stage aggregates",
        "Upload the part",
    ]


def test_each_part_runs_both_sides_itself():
    workflow = yaml.safe_load(WORKFLOW.read_text())
    assert set(workflow["jobs"]) == {"commits", "measure", "report"}
    commits = workflow["jobs"]["commits"]
    assert commits["if"] == RUN_CONDITION and "needs" not in commits
    assert commits["steps"] == [step_named("Choose the commits")]
    assert commits["outputs"] == {
        key: f"${{{{ steps.commits.outputs.{key} }}}}"
        for key in ("base", "head", "base_name", "head_name")
    }
    measure, report = (workflow["jobs"][name] for name in ("measure", "report"))
    assert measure["name"] == (
        "Measure ${{ matrix.part.name }} ${{ matrix.part.k }} of ${{ matrix.part.n }}"
    )
    assert measure["strategy"] == {
        "fail-fast": False,
        "matrix": {
            "part": [
                {"name": part, "k": k, "n": count}
                for part, count in SHARES.items()
                for k in range(1, count + 1)
            ]
        },
    }
    assert measure["needs"] == "commits"
    assert measure["if"] == RUN_CONDITION
    assert measure["runs-on"] == "ubuntu-24.04-arm"
    for name in (
        "Check out the head",
        "Choose the base",
        "Check out the base",
        "Add swap space",
        "Measure base and head",
    ):
        step = step_named(name)
        assert step in measure["steps"] and "if" not in step
    assert step_named("Measure base and head")["env"]["PART"] == (
        "${{ matrix.part.name }}"
    )
    assert step_named("Measure base and head")["env"]["SHARE"] == (
        "${{ matrix.part.k }}/${{ matrix.part.n }}"
    )
    assert report["name"] == "Aggregate impact"
    assert report["needs"] == "measure"
    assert report["if"] == f"always() && ({RUN_CONDITION})"
    assert report["timeout-minutes"] == 15
    assert step_named("Compare base with head") in report["steps"]
    assert step_named("Compare base with head")["env"]["COMPLETE"] == (
        "${{ needs.measure.result == 'success' && steps.model.outcome == 'success' "
        "&& steps.reforms.outcome == 'success' }}"
    )
    assert step_named("Fail on a structural failure") in report["steps"]
    assert step_named("Check out the reporting tool")["with"]["ref"] == (
        "${{ needs.measure.outputs.head_sha || github.sha }}"
    )
    assert measure["outputs"] == {"head_sha": "${{ steps.head.outputs.commit }}"}
    assert step_named("Check out the head")["id"] == "head"


def runs(job, event, draft=False, fork=False):
    """Whether a job's condition holds for an event, as Actions reads it."""
    text = yaml.safe_load(WORKFLOW.read_text())["jobs"][job]["if"]
    for name, value in {
        "always()": True,
        "github.event_name": event,
        "github.event.pull_request.draft": draft,
        "github.event.pull_request.head.repo.full_name": "a" if fork else "us",
        "github.repository": "us",
    }.items():
        text = re.sub(re.escape(name) + r"(?![\w.])", repr(value), text)
    assert "github." not in text, text
    text = text.replace("&&", " and ").replace("||", " or ")
    return bool(eval(re.sub(r"!(?!=)", " not ", text)))  # noqa: S307


def test_a_draft_has_no_report_until_it_is_ready():
    """Marking a draft ready starts the report, and nothing else is skipped."""
    # PyYAML reads the bare key "on" as True.
    triggers = yaml.safe_load(WORKFLOW.read_text())[True]
    assert set(triggers) == {"pull_request", "workflow_dispatch"}
    # The three that GitHub uses by default, and the one a ready draft sends.
    assert set(triggers["pull_request"]["types"]) == {
        "opened",
        "synchronize",
        "reopened",
        "ready_for_review",
    }
    for job in ("commits", "measure", "report"):
        assert runs(job, "pull_request")
        assert not runs(job, "pull_request", draft=True)
        assert not runs(job, "pull_request", fork=True)
        # Somebody who asks for a report by hand gets it, on a draft's branch too.
        assert runs(job, "workflow_dispatch", draft=None, fork=True)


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
            "policyengine_uk/tests/aggregate_impact/test_aggregate_impact_shares.py",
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
    assert (
        starts_a_run(
            path, yaml.safe_load(WORKFLOW.read_text())[True]["pull_request"]["paths"]
        )
        == starts
    )


def test_the_trigger_paths_leave_out_tests_after_the_model_and_keep_the_pin():
    paths = yaml.safe_load(WORKFLOW.read_text())[True]["pull_request"]["paths"]
    model = paths.index("policyengine_uk/**")
    tests = paths.index("!policyengine_uk/tests/**")
    pin = paths.index("policyengine_uk/tests/certified_dataset.yaml")
    assert model < tests < pin


def test_the_shares_measure_each_component_and_reform_once():
    """The shares check each of the shipped partition's components, and cost
    each standard reform, exactly once."""
    matrix = yaml.safe_load(WORKFLOW.read_text())["jobs"]["measure"]["strategy"]
    every = {
        "model": load_partition(default_partition_path()).component_variables(),
        "reforms": [reform.id for reform in load_reforms()],
    }
    assert every["model"] and every["reforms"]
    for part, items in every.items():
        shares = [entry for entry in matrix["matrix"]["part"] if entry["name"] == part]
        assert {entry["n"] for entry in shares} == {len(shares)}, part
        assert sorted(entry["k"] for entry in shares) == list(range(1, len(shares) + 1))
        chosen = [
            item
            for entry in shares
            for item in share_items(part, items, (entry["k"], entry["n"]))
        ]
        assert sorted(chosen, key=items.index) == items, part


def test_the_survey_token_and_comment_permissions_are_separate():
    workflow = yaml.safe_load(WORKFLOW.read_text())
    measure, report = (workflow["jobs"][name] for name in ("measure", "report"))
    assert workflow["permissions"] == {"contents": "read"}
    assert measure.get("permissions", workflow["permissions"]) == {"contents": "read"}
    assert report["permissions"] == {
        "contents": "read",
        "issues": "write",
        "pull-requests": "write",
    }
    assert "secrets." not in str(report)
    assert "HUGGING_FACE_TOKEN" not in str(report)
    assert "HUGGING_FACE_TOKEN" not in str(workflow.get("env"))
    assert step_named("Measure base and head")["env"]["HUGGING_FACE_TOKEN"] == (
        "${{ secrets.HUGGING_FACE_TOKEN }}"
    )
    assert WORKFLOW.read_text().count("secrets.HUGGING_FACE_TOKEN") == 1
    assert "uv sync" not in str(report)
    assert "numpy==" in step_named("Install the report dependencies")["run"]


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
    [post] = [
        s for s in steps("report") if s.get("name", "").startswith("Post or update")
    ]
    assert post["if"] == "always() && github.event_name == 'pull_request'"
    assert "continue-on-error" not in post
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
    assert head["ref"] == "${{ needs.commits.outputs.head }}"
    choose = step_named("Choose the base")
    assert choose["id"] == "base"
    assert choose["env"]["BASE"] == "${{ needs.commits.outputs.base }}"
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
            {"base": "sha-main", "head": SHA, "base_name": "main", "head_name": "dev"},
        ),
        (
            {"INPUT_BASE": "2.139.0", "INPUT_HEAD": "me/fix#12"},
            {
                "base": "sha-2.139.0",
                "head": "sha-me%2Ffix%2312",
                "base_name": "2.139.0",
                "head_name": "me/fix#12",
            },
        ),
    ],
)
def test_a_dispatch_compares_the_commits_it_names(tmp_path, inputs, expected):
    """The names become commits once, before either part starts."""
    gh = tmp_path / "bin" / "gh"
    gh.parent.mkdir()
    gh.write_text(
        '#!/bin/bash\n[ "$*" = "api repos/us/uk/commits/${2##*/} --jq .sha" ] || exit 1\n'
        '[ "${2##*/}" != gone ] || exit 1\necho "sha-${2##*/}"\n'
    )
    gh.chmod(0o755)
    github = {
        "PATH": f"{gh.parent}{os.pathsep}{os.environ['PATH']}",
        "GITHUB_REPOSITORY": "us/uk",
    }
    process, outputs = run_step(
        "Choose the commits",
        tmp_path,
        EVENT="workflow_dispatch",
        GITHUB_SHA=SHA,
        GITHUB_REF_NAME="dev",
        **inputs,
        **github,
    )
    assert process.returncode == 0, process.stdout + process.stderr
    assert outputs == expected
    process, outputs = run_step(
        "Choose the commits",
        tmp_path,
        EVENT="workflow_dispatch",
        GITHUB_SHA=SHA,
        GITHUB_REF_NAME="dev",
        INPUT_BASE="gone",
        **github,
    )
    assert process.returncode != 0 and outputs == {}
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


# Move only the staged files between stand-in runners.


def _runner(tmp_path):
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
    return {
        "RUNNER_TEMP": str(tmp_path / "runner_temp"),
        "GITHUB_STEP_SUMMARY": str(tmp_path / "step_summary.md"),
        "GITHUB_SERVER_URL": "https://github.com",
        "GITHUB_REPOSITORY": "PolicyEngine/policyengine-uk",
        "GITHUB_RUN_ID": "1",
    }


def _files(folder):
    return {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}


def _stage(workspace, runner, part, report, skipped=False):
    expected = {"head/result.json"}
    if not skipped:
        expected.add("base/result.json")
    if part == "model":
        expected.add("deciles.json")
        for step in ("Compare deciles", "Delete household detail"):
            process, _ = run_step(step, workspace, **runner)
            assert process.returncode == 0, process.stdout + process.stderr
        assert not list((workspace / "measured").rglob(PRIVATE_DIRECTORY))
    # Any broader copy of the measurement directory would pick this up.
    (workspace / "measured/head/other.txt").write_text("must stay here")
    process, _ = run_step(
        "Stage aggregates", workspace, DECILES=str(part == "model").lower()
    )
    assert process.returncode == 0, process.stdout + process.stderr
    assert _files(workspace / "transfer") == expected
    shutil.copytree(
        workspace / "transfer", report / "parts" / f"aggregate-impact-{part}-1"
    )


def test_a_dependabot_run_is_reported_as_skipped_and_passes(tmp_path):
    """Both runners skip the survey. The report still runs the head's tool."""
    report = tmp_path / "final"
    runner = _runner(report)
    for part in PARTS:
        workspace = tmp_path / part
        env = _runner(workspace)
        measured, _ = run_step(
            "Measure base and head",
            workspace,
            PART=part,
            SHARE="1/1",
            ACTOR="dependabot[bot]",
            **env,
        )
        assert measured.returncode == 0, measured.stdout + measured.stderr
        assert "Dependabot runs have no data access" in measured.stdout
        _stage(workspace, env, part, report, skipped=True)

    compared, outputs = run_step(
        "Compare base with head",
        report,
        ACTOR="dependabot[bot]",
        COMPLETE="true",
        **runner,
    )
    assert compared.returncode == 0, compared.stdout + compared.stderr
    assert outputs["status"] == "0", compared.stdout + compared.stderr
    comment = (report / "report" / "comment.md").read_text()
    assert "## Aggregate impact on certified data: skipped" in comment
    assert _files(report / "report") == {
        "head/result.json",
        "comment.md",
        "summary.json",
    }
    assert step_named("Fail on a structural failure")["if"] == (
        "steps.compare.outputs.status != '0'"
    )


@pytest.mark.parametrize("part", PARTS)
def test_only_dependabot_may_skip_a_run_with_no_data_access(tmp_path, part):
    """Any other run with no token fails the job instead of skipping."""
    shutil.copytree(
        REPO / "policyengine_uk" / "utils" / "aggregate_impact",
        tmp_path / "head" / "policyengine_uk" / "utils" / "aggregate_impact",
    )
    (tmp_path / "runner_temp").mkdir()
    measured, _ = run_step(
        "Measure base and head",
        tmp_path,
        ACTOR="a-maintainer",
        PART=part,
        RUNNER_TEMP=str(tmp_path / "runner_temp"),
    )
    assert measured.returncode != 0
    assert "::error::HUGGING_FACE_TOKEN is not available" in measured.stdout
    assert not (tmp_path / "measured" / "head" / "result.json").exists()


def _sample_part(part, side):
    rec = Recorder()
    rec.metric("population.household", "Households", "population", "count", 2026, 100)
    for key in (*REQUIRED_CHECKS, "model:unchanged"):
        rec.check(key, key, True)
    return {
        "schema": TOOL_SCHEMA,
        "part": part,
        "label": side,
        "status": "ok",
        "years": [2026],
        "provenance": {
            "git_sha": side,
            "dataset": {"verified_sha256": "survey"},
            "tool_sha256": "tool",
            "definitions_sha256": "defs",
            "reforms_sha256": "reforms",
            "spec_sha256": "spec",
            "metrics_version": "version",
        },
        "partition": {"sha256": "partition"},
        "runtime": {
            "policyengine_uk_fingerprint": side,
            "distributions": ["numpy==1"],
            "distributions_sha256": "packages",
            "machine": "arm",
            "python": "3.13",
        },
        "metrics": list(rec.metrics.values()),
        "checks": list(rec.checks.values()),
        "guard": {"status": "skipped"},
        "reforms": [],
        "timings": {
            "year_2026": 1,
            "counted_once" if part == "model" else "reforms": 2,
            "total": 3,
        },
    }


def _stage_sample(workspace, part, report):
    runner = _runner(workspace)
    if part == "model":
        shutil.copytree(
            workspace / "head/policyengine_uk/utils/aggregate_impact",
            workspace / "runner_temp/tool/pe_uk_aggregate_impact",
        )
    for side in ("base", "head"):
        households = None
        if part == "model":
            households = {
                "2026": {
                    "household_id": np.arange(100),
                    "household_weight": np.ones(100),
                    "household_count_people": np.ones(100),
                    "decile": np.repeat(np.arange(1, 11), 10),
                    "income": np.full(100, 100 if side == "base" else 110),
                }
            }
        write_result(
            workspace / "measured" / side, _sample_part(part, side), households
        )
    _stage(workspace, runner, part, report)


@pytest.mark.parametrize(
    "problem", [None, "missing", "cut off", "truncated", "cancelled", "no deciles"]
)
def test_report_scripts_require_both_complete_parts(tmp_path, problem):
    report = tmp_path / "final"
    runner = _runner(report)
    for part in PARTS:
        if problem == "cut off" and part == "reforms":
            continue  # Timed out before upload.
        _stage_sample(tmp_path / part, part, report)
    if problem == "missing":
        (report / "parts/aggregate-impact-model-1/base/result.json").unlink()
    if problem == "truncated":
        (report / "parts/aggregate-impact-reforms-1/head/result.json").write_text(
            '{"part":'
        )
    if problem == "no deciles":
        (report / "parts/aggregate-impact-model-1/deciles.json").unlink()
    # A cancelled rerun can still find two complete artifacts.
    complete = "false" if problem in ("cut off", "cancelled") else "true"
    compared, outputs = run_step(
        "Compare base with head", report, COMPLETE=complete, **runner
    )
    assert compared.returncode == 0, compared.stdout + compared.stderr
    folder = report / "report"
    comment = (folder / "comment.md").read_text()
    assert (report / "step_summary.md").read_text() == comment
    if problem is None:
        assert outputs["status"] == "0", compared.stdout + compared.stderr
        assert "## Aggregate impact on certified data: pass" in comment
        assert _files(folder) == {
            "base/result.json",
            "head/result.json",
            "comment.md",
            "summary.json",
        }
        summary = json.loads((folder / "summary.json").read_text())
        assert summary["deciles"]["2026"][0]["mean_change"] == 10
        return
    assert outputs["status"] != "0"
    assert "## Aggregate impact on certified data: FAIL" in comment
    if problem in ("missing", "cut off", "truncated"):
        assert ("model part" if problem == "missing" else "reforms part") in comment
    if problem == "no deciles":
        assert "Cannot read the model's decile comparison" in comment
    if problem != "cancelled":
        assert json.loads((folder / "summary.json").read_text())["status"] == "fail"
    failure, _ = run_step("Fail on a structural failure", report)
    assert failure.returncode != 0


# Stands in for a side's Python. Each side waits for the other to start, so
# two sides measured one after the other never both finish. A side listed in
# KILLED_ONCE kills itself the first time, as the kernel does when memory runs
# out, and leaves no result.
STAND_IN = """#!/bin/bash
side=$(basename "$PWD")
[[ " $* " == *" --part $PART --share $SHARE "* ]] || exit 1
[ "$side" = base ] && other=head || other=base
echo "$side" >> "$RUNNER_TEMP/starts"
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


@pytest.mark.parametrize("part", PARTS)
@pytest.mark.parametrize("killed", ["", "base", "head", "base head"])
def test_both_sides_run_at_once_and_a_killed_one_runs_again(tmp_path, killed, part):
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
        "Measure base and head",
        tmp_path,
        HUGGING_FACE_TOKEN="not-a-token",
        GITHUB_WORKSPACE=str(tmp_path),
        RUNNER_TEMP=str(tmp_path / "runner_temp"),
        KILLED_ONCE=killed,
        PART=part,
        SHARE="2/6",
    )

    assert measured.returncode == 0, measured.stdout + measured.stderr
    starts = (tmp_path / "runner_temp" / "starts").read_text().split()
    assert sorted(starts[:2]) == ["base", "head"]
    assert starts[2:] == killed.split()
    for side in ("base", "head"):
        assert (tmp_path / "measured" / side / "result.json").exists()
        warned = f"The {side} measurement was killed" in measured.stdout
        assert warned == (side in killed.split())


# Swap, memory watchdog and time limit (#3173).


def test_timeout_covers_parallel_plus_single_side_fallback_under_github_limit():
    """Worst case for one share: ~40 min with both sides at once on the
    slower runners (in December 2026 the counted-once check took about 160
    min a side and the reforms about 100, both sides at once ~15% longer,
    in six and five shares) + ~35 min to rerun a killed side alone + 15 min
    other steps = 90 min, while staying below GitHub-hosted runners'
    360-min cap."""
    workflow = yaml.safe_load(WORKFLOW.read_text())
    timeout = workflow["jobs"]["measure"]["timeout-minutes"]
    worst_case_min = 40 + 35 + 15
    assert worst_case_min <= timeout < 360
    assert timeout == 120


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
    measure_script = step_named("Measure base and head")["run"]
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
        "Measure base and head",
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
        "Measure base and head",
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
