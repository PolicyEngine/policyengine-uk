import subprocess
import pytest
V = "750f3248c0c970f9c0606a8726a88dfb5baef1ef"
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
