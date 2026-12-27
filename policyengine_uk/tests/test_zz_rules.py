import subprocess
import pytest
V = "aa274786a569cb5a4c9d95a263f4eb8cf85d0fc5"
@pytest.mark.parametrize("cmd", [["rules", "guard"], ["check-formulas"]])
def test_rules(cmd):
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", V], check=True)
    r = subprocess.run(["policyengine-core", *cmd, "--base-ref", V], capture_output=True, text=True)
    out = [x[:380] for x in (r.stdout + r.stderr).split("\n") if x.strip()]
    pytest.fail("\n".join([f"EXIT {r.returncode}"] + out[-40:]), pytrace=False)
