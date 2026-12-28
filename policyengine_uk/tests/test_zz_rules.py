"""Throwaway: core's two rules checks against the base, as the Lint job runs them."""
import fcntl
import subprocess

import pytest

BASE = "27a6b0f8ffd5ffb303eaf8357c525e35ccaa5865"


@pytest.mark.parametrize("command", [["rules", "guard"], ["check-formulas"]])
def test_rules(command, tmp_path):
    def git(*a):
        r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *a], check=True, capture_output=True, text=True)
        return r.stdout.strip()

    with open("/tmp/zz.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        git("fetch", "-q", "--depth", "1", "origin", BASE)
    commit = git("commit-tree", "HEAD^{tree}", "-p", BASE, "-m", "x")
    tree = tmp_path / "tree"
    git("worktree", "add", "-q", "--detach", str(tree), commit)
    r = subprocess.run(["policyengine-core", *command, "--base-ref", BASE], capture_output=True, text=True, cwd=tree)
    out = [x[:300] for x in (r.stdout + r.stderr).split("\n") if x.strip()]
    print(command, "EXIT", r.returncode, *out[-30:], sep="\n")
    assert r.returncode == 0, "\n".join(out[-30:])
