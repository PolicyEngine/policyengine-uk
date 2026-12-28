import subprocess, sys, tempfile, re
from pathlib import Path
import pytest


def test_profile():
    out = tempfile.mktemp()
    subprocess.run([sys.executable, str(Path(__file__).with_name("zz_speed.py")), out], check=True)
    lines = [re.sub(r"/home/runner/work/policyengine-uk/policyengine-uk/", "", x)[:190] for x in open(out + ".prof").read().split("\n") if x.strip()]
    pytest.fail(open(out).read() + "\n" + "\n".join(lines[:80]), pytrace=False)
