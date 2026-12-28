"""The version commit only ever extends main, and the tag marks the release.

``.github/prepare_release.py`` makes the release workflow's version commit and
``.github/publish-git-tag.sh`` tags it. These tests run both against real git
repositories (a bare remote and clones in a temporary directory), with a
stand-in for towncrier, and hold them to:

1. With no changelog fragments, or when main's tip is already a version
   commit (a run queued behind another), nothing is committed or pushed.
   Fragments are counted as this tree's bump_version.py counts them: only
   those towncrier consumes once #2324 is in, every file before.
2. After a release, the remote branch's tip is the version commit, whose only
   parent is the tip the run fetched: history is extended, never rewritten.
   The commit deletes the fragments, adds them to the changelog and raises
   the version, in pyproject.toml and in uv.lock's entry for the package,
   and changes nothing else (a dependency sharing the old version keeps it).
3. Race: when another commit reaches main after the run fetched it, the run
   tries again on the new tip. The version and changelog then describe the
   new tip, and the other commit stays in history.
4. The guard refuses a version commit that changes another file, adds a
   file, changes more of pyproject.toml than the version, does not raise
   the version, or changes uv.lock beyond moving the package's own entry to
   the new version. A version commit that leaves uv.lock alone (as they
   all did before it moved with the version) passes.
5. A push rejected for any reason other than main moving fails at once.
6. ``--github-output`` appends ``key=value`` lines and keeps what was there.
7. The tag script tags the given commit, not HEAD, with an annotated tag;
   a re-run is a no-op; it never moves an existing tag; it rejects a bad
   version or commit; it fails, not passes, when it cannot list origin's
   tags.
8. A push that landed although git reported a failure counts as pushed, so
   the release is not lost to a retry that finds a versioned tip.
9. --verify accepts exactly a commit with one parent, the version subject
   and only versioning changes, whoever wrote it, and returns its version.
10. With ``--hold-for-queue``, no version commit is pushed while the merge
   queue is testing a group for this branch and the last version commit is
   younger than the limit, even if the group appears after the commit is made.
   A group already on main, another branch's group, or a queue that cannot be
   listed never holds a release. The workflow holds on a push or the schedule,
   and never on a dispatch or a re-run, which no other run can replace. The
   schedule does nothing in a fork.
"""

import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
GITHUB_DIR = REPO_ROOT / ".github"
SCRIPT = GITHUB_DIR / "prepare_release.py"
TAG_SCRIPT = GITHUB_DIR / "publish-git-tag.sh"

if not SCRIPT.exists():
    pytest.skip(
        "the .github folder is not part of an installed package",
        allow_module_level=True,
    )

_spec = importlib.util.spec_from_file_location("prepare_release", SCRIPT)
prepare = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(prepare)

GIT_ENV = {
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
}

_bump_spec = importlib.util.spec_from_file_location(
    "bump_version_under_test", GITHUB_DIR / "bump_version.py"
)
_bump = importlib.util.module_from_spec(_bump_spec)
_bump_spec.loader.exec_module(_bump)
# Whether this tree's bump_version.py counts only the fragments towncrier
# consumes (#2324) or every file. prepare_release.py follows it either way.
TYPED_FRAGMENTS_ONLY = hasattr(_bump, "classify_fragments")

# Stands in for towncrier: moves the fragments towncrier consumes (the typed
# ones, where bump_version.py can tell) into CHANGELOG.md.
FAKE_TOWNCRIER = """
import pathlib, subprocess, sys
sys.dont_write_bytecode = True  # leave no __pycache__ in the checkout
sys.path.insert(0, ".github")
import bump_version
version = sys.argv[sys.argv.index("--version") + 1]
if hasattr(bump_version, "classify_fragments"):
    config = bump_version.load_towncrier_config(pathlib.Path("pyproject.toml"))
    typed, _ = bump_version.classify_fragments(pathlib.Path(config.directory), config)
    fragments = sorted(path for path, _ in typed)
else:
    fragments = sorted(
        p for p in pathlib.Path("changelog.d").iterdir()
        if p.name != ".gitkeep" and p.name.count(".") >= 2
    )
entries = "".join(p.read_text() for p in fragments)
changelog = pathlib.Path("CHANGELOG.md")
changelog.write_text(f"## [{version}]\\n\\n{entries}\\n" + changelog.read_text())
if fragments:
    subprocess.run(["git", "rm", "-q", *map(str, fragments)], check=True)
"""


# The project's own entry, as uv writes it, and a dependency that happens to
# share its version.
LOCK = """version = 1
revision = 3
requires-python = ">=3.11"

[[package]]
name = "demo"
version = "1.2.3"
source = { editable = "." }
dependencies = [
    { name = "lib" },
]

[[package]]
name = "lib"
version = "1.2.3"
source = { registry = "https://pypi.org/simple" }
"""


def lock_versions(repo, ref):
    lock = tomllib.loads(git(repo, "show", f"{ref}:uv.lock"))
    return {package["name"]: package["version"] for package in lock["package"]}


@pytest.fixture(autouse=True)
def git_env(monkeypatch):
    for name, value in GIT_ENV.items():
        monkeypatch.setenv(name, value)


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def remote(tmp_path):
    """A bare remote whose main has version 1.2.3 and one fragment."""
    seed = tmp_path / "seed"
    seed.mkdir()
    git(seed, "init", "-q", "-b", "main")
    (seed / ".github").mkdir()
    shutil.copy(GITHUB_DIR / "bump_version.py", seed / ".github" / "bump_version.py")
    (seed / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.2.3"\n\n[tool.x]\nkeep = 1\n\n'
        '[tool.towncrier]\ndirectory = "changelog.d"\n\n'
        '[[tool.towncrier.type]]\ndirectory = "added"\nname = "Added"\n\n'
        '[[tool.towncrier.type]]\ndirectory = "fixed"\nname = "Fixed"\n'
    )
    (seed / "CHANGELOG.md").write_text("## [1.2.3]\n")
    (seed / "uv.lock").write_text(LOCK)
    (seed / "changelog.d").mkdir()
    (seed / "changelog.d" / ".gitkeep").write_text("")
    (seed / "changelog.d" / "one.fixed.md").write_text("- Fixed one.\n")
    (seed / "towncrier.py").write_text(FAKE_TOWNCRIER)
    git(seed, "add", "-A")
    git(seed, "commit", "-qm", "seed")
    bare = tmp_path / "remote.git"
    git(tmp_path, "clone", "-q", "--bare", str(seed), str(bare))
    return bare


def clone(remote, path):
    git(remote.parent, "clone", "-q", str(remote), str(path))
    return path


def run(repo, **kwargs):
    kwargs.setdefault("towncrier", [sys.executable, "towncrier.py"])
    kwargs.setdefault("sleep", lambda seconds: None)
    return prepare.prepare_release(repo, **kwargs)


def version_at(repo, ref):
    return tomllib.loads(git(repo, "show", f"{ref}:pyproject.toml"))["project"][
        "version"
    ]


def test_no_fragments_means_no_release(remote, tmp_path):
    work = clone(remote, tmp_path / "work")
    git(work, "rm", "-q", "changelog.d/one.fixed.md")
    git(work, "commit", "-qm", "no fragments")
    git(work, "push", "-q", "origin", "HEAD:main")
    tip = git(remote, "rev-parse", "main")

    result = run(work)

    assert result["committed"] == "false" and result["pushed"] == "false"
    assert result["sha"] == tip == git(remote, "rev-parse", "main")
    assert result["version"] == "1.2.3"


def test_untyped_files_alone_mean_no_release(remote, tmp_path):
    work = clone(remote, tmp_path / "work")
    git(work, "rm", "-q", "changelog.d/one.fixed.md")
    (work / "changelog.d" / "1005.md").write_text("Untyped.\n")
    git(work, "add", "-A")
    git(work, "commit", "-qm", "only an untyped file")
    git(work, "push", "-q", "origin", "HEAD:main")
    tip = git(remote, "rev-parse", "main")

    result = run(work)

    if TYPED_FRAGMENTS_ONLY:
        # towncrier would consume nothing, so there is nothing to release.
        assert result["committed"] == result["pushed"] == "false"
        assert result["sha"] == tip == git(remote, "rev-parse", "main")
        assert result["version"] == "1.2.3"
    else:
        # An older bump_version.py counts the untyped file: a patch release
        # with an empty changelog entry, as the old workflow made.
        assert result["committed"] == result["pushed"] == "true"
        assert result["version"] == "1.2.4"


def test_a_versioned_tip_means_no_release(remote, tmp_path):
    work = clone(remote, tmp_path / "work")
    first = run(work)
    assert first["pushed"] == "true"
    # A new merge with a fragment, and a file towncrier does not consume,
    # which the release leaves behind.
    other = clone(remote, tmp_path / "other")
    (other / "changelog.d" / "two.fixed.md").write_text("Fixed two.\n")
    (other / "changelog.d" / "1005.md").write_text("Untyped.\n")
    git(other, "add", "-A")
    git(other, "commit", "-qm", "a merge with a fragment")
    git(other, "push", "-q", "origin", "HEAD:main")
    second = run(work)
    assert second["pushed"] == "true"  # a new merge: released as a patch
    assert second["version"] == "1.2.5"

    third = run(work)

    assert third["committed"] == third["pushed"] == "false"
    assert third["sha"] == second["sha"] == git(remote, "rev-parse", "main")
    assert third["version"] == "1.2.5"


def test_a_release_extends_main_by_one_version_commit(remote, tmp_path, monkeypatch):
    # Bytecode writing on, as on a runner, so the no-__pycache__ check below
    # tests prepare_release.py rather than this machine's settings.
    monkeypatch.setattr(sys, "dont_write_bytecode", False)
    monkeypatch.setattr(sys, "pycache_prefix", None)
    monkeypatch.delenv("PYTHONDONTWRITEBYTECODE", raising=False)
    monkeypatch.delenv("PYTHONPYCACHEPREFIX", raising=False)
    work = clone(remote, tmp_path / "work")
    before = git(remote, "rev-parse", "main")

    result = run(work)

    assert result["committed"] == result["pushed"] == "true"
    assert result["version"] == "1.2.4"  # a .fixed fragment is a patch
    tip = git(remote, "rev-parse", "main")
    assert result["sha"] == tip and result["base"] == before
    assert git(remote, "rev-list", "--parents", "-n", "1", tip).split() == [tip, before]
    assert git(remote, "log", "-1", "--format=%s", tip) == "Update package version"
    assert git(remote, "log", "-1", "--format=%an <%ae>", tip) == (
        f"{prepare.BOT_NAME} <{prepare.BOT_EMAIL}>"
    )
    assert sorted(git(remote, "diff", "--name-status", before, tip).splitlines()) == [
        "D\tchangelog.d/one.fixed.md",
        "M\tCHANGELOG.md",
        "M\tpyproject.toml",
        "M\tuv.lock",
    ]
    assert version_at(remote, tip) == "1.2.4"
    assert lock_versions(remote, tip) == {"demo": "1.2.4", "lib": "1.2.3"}
    assert "- Fixed one." in git(remote, "show", f"{tip}:CHANGELOG.md")
    # Reading the tip's bump_version.py leaves nothing behind in the checkout.
    assert git(work, "status", "--porcelain", "--untracked-files=all") == ""
    assert not (work / ".github" / "__pycache__").exists()


def test_a_race_versions_the_new_tip(remote, tmp_path):
    work = clone(remote, tmp_path / "work")
    other = clone(remote, tmp_path / "other")
    raced = []

    def someone_merges_first():
        if raced:
            return
        (other / "changelog.d" / "two.added.md").write_text("- Added two.\n")
        (other / "feature.txt").write_text("feature\n")
        git(other, "add", "-A")
        git(other, "commit", "-qm", "a merge lands")
        git(other, "push", "-q", "origin", "HEAD:main")
        raced.append(git(other, "rev-parse", "HEAD"))

    result = run(work, before_push=someone_merges_first)

    [merge] = raced
    tip = git(remote, "rev-parse", "main")
    assert result["sha"] == tip and result["base"] == merge
    assert git(remote, "rev-list", "--parents", "-n", "1", tip).split() == [tip, merge]
    # Both fragments, and an added one makes it a minor release.
    assert result["version"] == version_at(remote, tip) == "1.3.0"
    changelog = git(remote, "show", f"{tip}:CHANGELOG.md")
    assert "- Fixed one." in changelog and "- Added two." in changelog
    assert git(remote, "merge-base", "--is-ancestor", merge, tip) == ""


def test_main_that_keeps_moving_eventually_fails(remote, tmp_path):
    work = clone(remote, tmp_path / "work")
    other = clone(remote, tmp_path / "other")

    merges = []

    def someone_always_merges_first():
        merges.append(1)
        (other / "x.txt").write_text(f"merge {len(merges)}\n")
        git(other, "add", "-A")
        git(other, "commit", "-qm", "another merge")
        git(other, "pull", "-q", "--rebase", "origin", "main")
        git(other, "push", "-q", "origin", "HEAD:main")

    with pytest.raises(prepare.ReleaseError, match="kept moving"):
        run(work, max_attempts=3, before_push=someone_always_merges_first)
    assert len(merges) == 3
    # Nothing of ours reached main.
    assert "Update package version" not in git(remote, "log", "--format=%s", "main")


def test_a_rejected_push_that_is_not_a_race_fails_at_once(remote, tmp_path):
    hook = remote / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\necho 'rejected by policy' >&2\nexit 1\n")
    hook.chmod(0o755)
    work = clone(remote, tmp_path / "work")
    attempts = []

    with pytest.raises(prepare.ReleaseError, match="has not moved"):
        run(work, before_push=lambda: attempts.append(1))
    assert len(attempts) == 1


def version_by_hand(work, version="1.2.4", lock=None):
    """Commit a version commit made by hand on HEAD; returns the base."""
    base = git(work, "rev-parse", "HEAD")
    git(work, "rm", "-q", "changelog.d/one.fixed.md")
    (work / "CHANGELOG.md").write_text("## [1.2.4]\n- Fixed one.\n## [1.2.3]\n")
    pyproject = (work / "pyproject.toml").read_text()
    pyproject = pyproject.replace('version = "1.2.3"', f'version = "{version}"')
    (work / "pyproject.toml").write_text(pyproject)
    if lock is not None:
        (work / "uv.lock").write_text(lock)
    return base


DEMO = 'name = "demo"\nversion = "1.2.3"'
LIB = 'name = "lib"\nversion = "1.2.3"'


@pytest.mark.parametrize(
    "fault",
    [
        "another file",
        "a new file",
        "more of pyproject",
        "no version rise",
        "a dependency in the lock",
        "another version in the lock",
        "more of the lock",
    ],
)
def test_the_guard_refuses_more_than_versioning(remote, tmp_path, fault):
    work = clone(remote, tmp_path / "work")
    lock = LOCK.replace(DEMO, DEMO.replace("1.2.3", "1.2.4"))
    if fault == "a dependency in the lock":
        lock = lock.replace(LIB, LIB.replace("1.2.3", "1.2.4"))
    if fault == "another version in the lock":
        lock = LOCK.replace(DEMO, DEMO.replace("1.2.3", "1.2.5"))
    if fault == "more of the lock":
        lock = lock.replace('{ name = "lib" },\n', "")
    base = version_by_hand(
        work, "1.2.3" if fault == "no version rise" else "1.2.4", lock=lock
    )
    if fault == "more of pyproject":
        pyproject = (work / "pyproject.toml").read_text()
        (work / "pyproject.toml").write_text(pyproject.replace("keep = 1", "keep = 2"))
    if fault == "another file":
        (work / "towncrier.py").write_text("# changed\n")
    if fault == "a new file":
        (work / "new.txt").write_text("new\n")
    git(work, "add", "-A")
    git(work, "commit", "-qm", "Update package version")

    with pytest.raises(prepare.ReleaseError, match="more than versioning"):
        prepare.check_release_diff(prepare.Git(work), base, "HEAD")


@pytest.mark.parametrize("lock_moves", [True, False])
def test_the_guard_accepts_the_lock_moving_with_the_version_or_not(
    remote, tmp_path, lock_moves
):
    work = clone(remote, tmp_path / "work")
    lock = LOCK.replace(DEMO, DEMO.replace("1.2.3", "1.2.4")) if lock_moves else None
    base = version_by_hand(work, lock=lock)
    git(work, "add", "-A")
    git(work, "commit", "-qm", "Update package version")

    prepare.check_release_diff(prepare.Git(work), base, "HEAD")


def test_github_output_is_appended(remote, tmp_path, capsys, monkeypatch):
    work = clone(remote, tmp_path / "work")
    output = tmp_path / "github_output"
    output.write_text("earlier=1\n")
    monkeypatch.setattr(prepare.time, "sleep", lambda seconds: None)

    rc = prepare.main(
        [
            "--repo",
            str(work),
            "--towncrier",
            f"{sys.executable} towncrier.py",
            "--github-output",
            str(output),
        ]
    )

    assert rc == 0
    lines = output.read_text().splitlines()
    assert lines[0] == "earlier=1"
    values = dict(line.split("=", 1) for line in lines[1:])
    assert values["committed"] == values["pushed"] == "true"
    assert values["sha"] == git(remote, "rev-parse", "main")
    assert set(values) == {"committed", "pushed", "version", "sha", "base"}


def test_a_push_that_landed_but_reported_failure_counts(remote, tmp_path):
    work = clone(remote, tmp_path / "work")

    class FlakyGit(prepare.Git):
        def run(self, *args, check=True):
            result = super().run(*args, check=check)
            if args and args[0] == "push":
                # The server took the push; the client saw an error.
                return subprocess.CompletedProcess(
                    result.args, 1, "", "connection reset"
                )
            return result

    result = run(work, git=FlakyGit(work))

    assert result["pushed"] == "true"
    assert result["sha"] == git(remote, "rev-parse", "main")


def test_verify_accepts_exactly_version_commits(remote, tmp_path, capsys):
    work = clone(remote, tmp_path / "work")
    made = run(work)
    assert prepare.main(["--repo", str(work), "--verify", made["sha"]]) == 0
    assert capsys.readouterr().out.strip() == "version=1.2.4"

    # A version commit by another author, as the old workflow made them.
    git(work, "checkout", "-q", "--detach", made["base"])
    git(work, "rm", "-q", "changelog.d/one.fixed.md")
    (work / "pyproject.toml").write_text(
        (work / "pyproject.toml").read_text().replace("1.2.3", "1.2.4")
    )
    (work / "CHANGELOG.md").write_text("## [1.2.4]\n- Fixed one.\n## [1.2.3]\n")
    git(work, "add", "-A")
    git(work, "commit", "-qm", "Update package version")
    by_hand = git(work, "rev-parse", "HEAD")
    assert prepare.main(["--repo", str(work), "--verify", by_hand]) == 0
    capsys.readouterr()

    # The same subject on a commit that also changes code.
    (work / "towncrier.py").write_text("# changed\n")
    git(work, "commit", "-qam", "Update package version")
    sneaky = git(work, "rev-parse", "HEAD")
    assert prepare.main(["--repo", str(work), "--verify", sneaky]) == 1
    # Another subject, a short SHA, a merge commit.
    assert prepare.main(["--repo", str(work), "--verify", made["base"]]) == 1
    assert prepare.main(["--repo", str(work), "--verify", by_hand[:12]]) == 1
    merge = git(
        work,
        "commit-tree",
        f"{made['sha']}^{{tree}}",
        "-p",
        made["base"],
        "-p",
        by_hand,
        "-m",
        "Update package version",
    )
    assert prepare.main(["--repo", str(work), "--verify", merge]) == 1


# Invariant 10: waiting for the merge queue.


def merge_with_a_fragment(remote, work, name):
    """Push one ordinary change to main, as a merge would."""
    git(work, "fetch", "-q", "origin", "main")
    git(work, "checkout", "-q", "-B", "main", "FETCH_HEAD")
    (work / "changelog.d" / f"{name}.fixed.md").write_text(f"- Fixed {name}.\n")
    git(work, "add", "-A")
    git(work, "commit", "-qm", f"Merge {name}")
    git(work, "push", "-q", "origin", "main")


def queue_a_group(work, branch="main", name="pr-7-abc"):
    """Leave a group GitHub is testing: a commit on main that main lacks."""
    git(work, "checkout", "-q", "--detach")
    git(work, "commit", "-q", "--allow-empty", "-m", "Merge pull request #7")
    ref = f"refs/heads/gh-readonly-queue/{branch}/{name}"
    git(work, "push", "-q", "origin", f"HEAD:{ref}")
    return git(work, "rev-parse", "HEAD"), ref


@pytest.fixture
def released(remote, tmp_path):
    """A remote with one release, then one unreleased merge. Returns the time too."""
    assert run(clone(remote, tmp_path / "first"))["pushed"] == "true"
    work = clone(remote, tmp_path / "people")
    at = int(git(work, "log", "-1", "--format=%ct"))
    merge_with_a_fragment(remote, work, "two")
    return remote, work, at


def test_a_release_waits_while_the_queue_tests_a_group(released, tmp_path, capsys):
    remote, work, at = released
    tip = git(remote, "rev-parse", "main")
    queue_a_group(work)
    held = run(
        clone(remote, tmp_path / "held"), hold_hours=6, now=lambda: at + 6 * 3600 - 1
    )
    assert (held["committed"], held["pushed"], held["sha"]) == ("false", "false", tip)
    assert git(remote, "rev-parse", "main") == tip
    assert "Not releasing yet" in capsys.readouterr().err
    # Without the option the same queue holds nothing.
    assert run(clone(remote, tmp_path / "now"))["pushed"] == "true"


def test_two_runs_that_make_the_same_commit_release_it_once(
    remote, tmp_path, monkeypatch
):
    # Two runs in the same second make the same commit, byte for byte. Git
    # accepts the second push, because main is already at that commit.
    for name in ("GIT_AUTHOR_DATE", "GIT_COMMITTER_DATE"):
        monkeypatch.setenv(name, "2026-12-24T00:00:00Z")
    asked, automatic = (clone(remote, tmp_path / name) for name in ("asked", "auto"))
    results = []

    second = run(automatic, before_push=lambda: results.append(run(asked)))

    assert results == [second] and second["pushed"] == "true"
    assert git(remote, "rev-parse", "main") == second["sha"]
    assert git(remote, "rev-parse", "main~1") == second["base"]
    assert git(remote, "show", "main:CHANGELOG.md").count("Fixed one.") == 1


def test_a_group_made_during_the_run_holds_the_push(released, tmp_path, monkeypatch):
    remote, work, at = released
    tip = git(remote, "rev-parse", "main")
    late = {"before_push": lambda: queue_a_group(work), "hold_hours": 6}
    held = run(clone(remote, tmp_path / "held"), now=lambda: at + 60, **late)
    assert (held["committed"], held["pushed"], held["sha"]) == ("false", "false", tip)
    assert git(remote, "rev-parse", "main") == tip
    # The age is the last released version's, not this run's own commit's,
    # which is made a minute later here.
    monkeypatch.setenv("GIT_COMMITTER_DATE", f"{at + 60} +0000")
    old = run(clone(remote, tmp_path / "old"), now=lambda: at + 6 * 3600, **late)
    assert (old["pushed"], old["version"]) == ("true", "1.2.5")
    assert old["sha"] == git(remote, "rev-parse", "main")


def test_a_release_waits_no_longer_than_the_limit(released, tmp_path):
    remote, work, at = released
    queue_a_group(work)
    result = run(
        clone(remote, tmp_path / "late"), hold_hours=6, now=lambda: at + 6 * 3600
    )
    assert result["pushed"] == "true"


def test_the_run_after_the_queue_empties_releases_every_fragment(released, tmp_path):
    remote, work, at = released
    _, ref = queue_a_group(work)
    options = {"hold_hours": 6, "now": lambda: at + 60}
    assert run(clone(remote, tmp_path / "held"), **options)["pushed"] == "false"
    merge_with_a_fragment(remote, work, "three")
    git(work, "push", "-q", "origin", f":{ref}")
    later = run(clone(remote, tmp_path / "later"), **options)
    assert later["pushed"] == "true"
    changelog = git(remote, "show", "main:CHANGELOG.md")
    assert "Fixed two." in changelog and "Fixed three." in changelog


def test_groups_that_are_not_waiting_hold_nothing(released, tmp_path):
    remote, work, at = released
    # A group that has just merged, whose branch GitHub has not deleted yet.
    group, _ = queue_a_group(work)
    git(work, "push", "-q", "origin", f"{group}:main")
    # A group for another protected branch.
    queue_a_group(work, branch="other")
    result = run(clone(remote, tmp_path / "go"), hold_hours=6, now=lambda: at + 60)
    assert result["pushed"] == "true"


def test_a_queue_that_cannot_be_listed_holds_nothing(released, tmp_path):
    remote, work, at = released
    sha, ref = queue_a_group(work)

    class Unlistable(prepare.Git):
        def run(self, *args, check=True):
            if args[0] == "ls-remote":
                # Git.run raises on a failure unless told not to check. The
                # listing broke off after its first line.
                if check:
                    raise prepare.ReleaseError("no network")
                return subprocess.CompletedProcess(
                    args, 128, f"{sha}\t{ref}\n", "no network"
                )
            return super().run(*args, check=check)

    repo = clone(remote, tmp_path / "go")
    result = run(repo, hold_hours=6, now=lambda: at + 60, git=Unlistable(repo))
    assert result["pushed"] == "true"


def test_the_first_release_never_waits(remote, tmp_path):
    work = clone(remote, tmp_path / "people")
    queue_a_group(work)
    assert run(clone(remote, tmp_path / "go"), hold_hours=6)["pushed"] == "true"


def versioning_job():
    import yaml

    workflow = yaml.safe_load(
        (GITHUB_DIR / "workflows" / "versioning.yaml").read_text(encoding="utf-8")
    )
    assert workflow[True]["schedule"], "the backstop for a held release"
    return workflow["jobs"]["Versioning"]


def evaluate(expression, **github):
    """A GitHub expression made of comparisons, and/or and format()."""
    expression = expression.strip().removeprefix("${{").removesuffix("}}")
    expression = re.sub(
        r"github\.([a-z_.]+)", lambda name: f"github[{name[1]!r}]", expression
    )
    expression = expression.replace("&&", " and ").replace("||", " or ")
    names = {"github": github, "format": lambda text, *args: text.format(*args)}
    return eval(" ".join(expression.split()), {"__builtins__": {}}, names)


def test_no_run_replaces_a_release_someone_asked_for():
    group = versioning_job()["concurrency"]["group"]

    def of(event, run_id, attempt=1):
        facts = {"event_name": event, "run_id": run_id, "run_attempt": attempt}
        return evaluate(group, **facts, **{"event.pull_request.number": 7})

    automatic = of("push", 1)
    assert of("push", 2) == of("schedule", 3) == automatic
    asked = [
        of("workflow_dispatch", 4),
        of("workflow_dispatch", 5),
        of("push", 1, attempt=2),
        of("schedule", 3, attempt=2),
    ]
    assert len({automatic, *asked}) == 5
    assert of("pull_request", 6) == of("pull_request", 8) == "release-dry-run-7"
    assert of("pull_request", 6, attempt=2) == "release-dry-run-7"


@pytest.mark.parametrize(
    "event,repository,message,runs",
    [
        ("schedule", "PolicyEngine/policyengine-uk", None, True),
        ("schedule", "someone/policyengine-uk", None, False),
        ("push", "PolicyEngine/policyengine-uk", "Merge pull request #7", True),
        ("push", "PolicyEngine/policyengine-uk", "Update package version", False),
        ("workflow_dispatch", "PolicyEngine/policyengine-uk", None, True),
        ("pull_request", "PolicyEngine/policyengine-uk", None, True),
    ],
)
def test_which_events_start_versioning(event, repository, message, runs):
    facts = {
        "event_name": event,
        "repository": repository,
        "event.head_commit.message": message,
    }
    assert evaluate(versioning_job()["if"], **facts) is runs


@pytest.mark.parametrize(
    "event,attempt,holds",
    [
        ("push", "1", True),
        ("schedule", "1", True),
        ("workflow_dispatch", "1", False),
        ("push", "2", False),
        ("schedule", "2", False),
    ],
)
def test_the_workflow_holds_only_unasked_releases(tmp_path, event, attempt, holds):
    """Run the workflow's own step with stand-ins that record the command."""
    (step,) = (
        step for step in versioning_job()["steps"] if step.get("id") == "version"
    )
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    # git fails, so a re-run finds no unpublished version commit to release.
    stand_ins = {
        "git": "exit 1\n",
        "uv": "echo towncrier==25.8.0\n",
        "python3": 'printf "%s\\n" "$@" > "$RUNNER_TEMP/command.txt"\n'
        'printf "committed=false\\nsha=abc\\nversion=1.2.3\\n" '
        '> "$RUNNER_TEMP/release.txt"\n',
    }
    for name, body in stand_ins.items():
        (bin_dir / name).write_text("#!/bin/sh\n" + body)
        (bin_dir / name).chmod(0o755)
    output = tmp_path / "output.txt"
    subprocess.run(
        ["bash", "-c", step["run"]],
        check=True,
        cwd=tmp_path,
        env={
            "PATH": f"{bin_dir}:/usr/bin:/bin",
            "EVENT": event,
            "RELEASE_SHA": "",
            "RUN_ATTEMPT": attempt,
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_OUTPUT": str(output),
        },
    )
    command = (tmp_path / "command.txt").read_text().split("\n")
    assert [part for part in command if part.startswith("--hold")] == (
        ["--hold-for-queue=6"] if holds else []
    )
    assert "release=false" in output.read_text()


# Invariant 7: the tag script.

bash = shutil.which("bash")


def tag(work, *args):
    return subprocess.run(
        [bash, str(TAG_SCRIPT), *args],
        cwd=work,
        capture_output=True,
        text=True,
    )


@pytest.mark.skipif(bash is None, reason="needs bash")
def test_the_tag_script_tags_the_given_commit(remote, tmp_path):
    work = clone(remote, tmp_path / "work")
    release_sha = git(work, "rev-parse", "HEAD")
    (work / "later.txt").write_text("later\n")
    git(work, "add", "-A")
    git(work, "commit", "-qm", "a later commit")
    message = tmp_path / "message.txt"
    message.write_text("demo 1.2.3\n\nhashes\n")

    first = tag(work, "1.2.3", release_sha, str(message))
    assert first.returncode == 0, first.stderr
    assert git(remote, "rev-parse", "1.2.3^{commit}") == release_sha
    assert git(remote, "cat-file", "-t", "1.2.3") == "tag"  # annotated
    assert "hashes" in git(remote, "tag", "-l", "--format=%(contents)", "1.2.3")

    again = tag(work, "1.2.3", release_sha)
    assert again.returncode == 0 and "nothing to do" in again.stdout

    later = git(work, "rev-parse", "HEAD")
    moved = tag(work, "1.2.3", later)
    assert moved.returncode == 1 and "leaving it alone" in moved.stderr
    assert git(remote, "rev-parse", "1.2.3^{commit}") == release_sha


@pytest.mark.skipif(bash is None, reason="needs bash")
@pytest.mark.parametrize(
    "version, sha",
    [
        ("1.2", "HEAD"),
        ("v1.2.3", "HEAD"),
        ("1.2.3", "abc123"),
        ("1.2.3", "0" * 40),
    ],
)
def test_the_tag_script_rejects_bad_input(remote, tmp_path, version, sha):
    work = clone(remote, tmp_path / "work")
    if sha == "HEAD":
        sha = git(work, "rev-parse", "HEAD")
    result = tag(work, version, sha)
    assert result.returncode == 2, result.stderr
    assert git(remote, "tag", "-l") == ""


@pytest.mark.skipif(bash is None, reason="needs bash")
def test_the_tag_script_fails_when_it_cannot_list_tags(remote, tmp_path):
    work = clone(remote, tmp_path / "work")
    sha = git(work, "rev-parse", "HEAD")
    git(work, "remote", "set-url", "origin", str(tmp_path / "gone.git"))
    result = tag(work, "1.2.3", sha)
    assert result.returncode == 1
    assert "cannot list origin's tags" in result.stderr
