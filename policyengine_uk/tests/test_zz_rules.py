import subprocess
import pytest
V = "aa274786a569cb5a4c9d95a263f4eb8cf85d0fc5"
def test_rules():
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", V], check=True)
    lines = []
    for cmd in (["rules", "guard"], ["check-formulas"]):
        r = subprocess.run(["policyengine-core", *cmd, "--base-ref", V], capture_output=True, text=True)
        out = [x[:380] for x in (r.stdout + r.stderr).split("\n") if x.strip()]
        lines += [f"{cmd} EXIT {r.returncode}"] + out[-45:]
    pytest.fail("\n".join(lines), pytrace=False)
