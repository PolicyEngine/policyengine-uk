import subprocess


def test_rules():
    run = subprocess.run(
        ["policyengine-core", "check-formulas"], capture_output=True, text=True
    )
    assert run.returncode == 0, (run.stdout + run.stderr)[-1500:]
