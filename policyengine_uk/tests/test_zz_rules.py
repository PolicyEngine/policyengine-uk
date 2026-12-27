import subprocess
import pytest
V = "d4c6d17f2bced16d7a1ae27dbc343b4815ad0de9"
def test_rules():
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", V], check=True)
    who = ["-c", "user.name=t", "-c", "user.email=t@example.org"]
    c = subprocess.run(["git", *who, "commit-tree", "HEAD^{tree}", "-p", V, "-m", "x"], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "checkout", "-q", "--detach", "-f", c], check=True)
    lines = []
    for cmd in (["rules", "guard"], ["check-formulas"]):
        r = subprocess.run(["policyengine-core", *cmd, "--base-ref", V], capture_output=True, text=True)
        out = [x[:380] for x in (r.stdout + r.stderr).split("\n") if x.strip()]
        lines += [f"{cmd} EXIT {r.returncode}"] + [x for x in out if "check-formulas:" in x or "rules:" in x or "EXIT" in x][-45:]
    pytest.fail("\n".join(lines), pytrace=False)
