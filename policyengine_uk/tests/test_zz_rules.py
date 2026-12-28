import subprocess

MAIN = "31c83315900b7443bdd74c6ea12b368ace11d9e6"


def call(*args):
    run = subprocess.run(args, capture_output=True, text=True)
    return run.returncode, (run.stdout + run.stderr)[-1500:]


def test_rules():
    assert call("git", "fetch", "--unshallow", "--filter=blob:none", "origin")[0] == 0
    changed = call("git", "diff", "--name-only", MAIN, "--", "policyengine_uk/reforms")
    assert "household_based_hitc.py" in changed[1]
    code, text = call("policyengine-core", "check-formulas", "--base-ref", MAIN)
    assert code == 0, text
