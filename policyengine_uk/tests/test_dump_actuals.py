import subprocess, sys
from pathlib import Path
import pytest
def test_dump():
    r = subprocess.run([sys.executable, "policyengine_uk/tests/_dump_actuals.py"], capture_output=True, text=True)
    p = Path("dump.txt")
    b = p.read_text() if p.exists() else "NO " + r.stdout[-1500:] + r.stderr[-1500:]
    pytest.fail("\n".join("@%02d@" % i + b[k:k+300] for i, k in enumerate(range(0, len(b), 300))), pytrace=False)
