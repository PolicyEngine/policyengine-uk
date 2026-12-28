"""Throwaway check, not for merging: the two rules checks of the Lint job."""

import subprocess

import pytest

BASE = "b6a491262666db41fbe30133cdb96f23f5bad356"


def test_rules():
    def git(*c):
        who = ["-c", "user.name=t", "-c", "user.email=t@example.org"]
        r = subprocess.run(
            ["git", *who, *c], check=True, capture_output=True, text=True
        )
        return r.stdout.strip()

    git("fetch", "-q", "--depth", "1", "origin", BASE)
    # A commit whose parent is the base, so the two have a commit in common.
    git("reset", "-q", "--soft", git("commit-tree", git("write-tree"), "-p", BASE, "-m", "x"))
    lines = []
    for command in (["rules", "guard"], ["check-formulas"]):
        r = subprocess.run(
            ["policyengine-core", *command, "--base-ref", BASE],
            capture_output=True,
            text=True,
        )
        out = [x[:300] for x in (r.stdout + r.stderr).split("\n") if x.strip()]
        lines += [f"{command} EXIT {r.returncode}", *out[-8:]]
    pytest.fail("\n".join(lines), pytrace=False)
