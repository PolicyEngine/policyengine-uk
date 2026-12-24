"""The weekly uv.lock refresh keeps policyengine-core at its qualified version.

The tests accept one policyengine-core version (test_core_version_gate.py).
The refresh ran a plain ``uv lock --upgrade``, which moved core to its newest
release, so its pull request failed as soon as core released again (#3213).

This runs the workflow's own step with a stand-in for uv that records its
arguments, so nothing is resolved or downloaded.
"""

import os
import subprocess
from pathlib import Path

import pytest
import yaml

from policyengine_uk.utils.stored_draws import QUALIFIED_CORE_VERSIONS

REPO = Path(__file__).resolve().parents[3]
WORKFLOW = REPO / ".github" / "workflows" / "weekly-uv-lock.yaml"

if not WORKFLOW.exists():
    # The release workflow tests the installed wheel, which has no .github.
    pytest.skip(
        "the .github folder is not part of an installed package",
        allow_module_level=True,
    )


def test_the_refresh_keeps_core_and_upgrades_everything_else(tmp_path):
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

    (core,) = QUALIFIED_CORE_VERSIONS
    assert (tmp_path / "arguments").read_text().splitlines() == [
        "lock",
        "--upgrade",
        "--upgrade-package",
        f"policyengine-core=={core}",
    ]
