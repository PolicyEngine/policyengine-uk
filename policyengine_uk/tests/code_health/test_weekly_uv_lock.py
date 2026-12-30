"""The weekly uv.lock refresh upgrades every package, policyengine-core included.

pyproject.toml accepts a range of core versions, so a new core release needs no
change here first. The refresh's pull request runs every test on the new core,
including the ones that approve a core version (core_approval_tests.txt).

This runs the workflow's own step with a stand-in for uv that records its
arguments, so nothing is resolved or downloaded.
"""

import os
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
WORKFLOW = REPO / ".github" / "workflows" / "weekly-uv-lock.yaml"

if not WORKFLOW.exists():
    # The release workflow tests the installed wheel, which has no .github.
    pytest.skip(
        "the .github folder is not part of an installed package",
        allow_module_level=True,
    )


def test_the_refresh_upgrades_every_package(tmp_path):
    (step,) = [
        step
        for step in yaml.safe_load(WORKFLOW.read_text())["jobs"]["lock"]["steps"]
        if step["name"] == "Upgrade uv.lock"
    ]
    uv = tmp_path / "uv"
    uv.write_text('#!/bin/bash\nprintf "%s\\n" "$@" > "$RUNNER_TEMP/arguments"\n')
    uv.chmod(0o755)

    subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]],
        cwd=REPO,
        env={
            **os.environ,
            "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
            "RUNNER_TEMP": str(tmp_path),
        },
        check=True,
    )

    assert (tmp_path / "arguments").read_text().splitlines() == ["lock", "--upgrade"]
