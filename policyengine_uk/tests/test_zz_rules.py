"""Throwaway check, not for merging: the two rules checks of the Lint job."""

import subprocess

import pytest

BASE = "f1a92af3a8bdc2016c501cc31312a98b7ca03898"


def test_rules():
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", BASE], check=False)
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
