"""Throwaway: prints what it finds and fails on purpose."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from chk_cmp import HERE, home_text, main_tree  # noqa: E402
from chk_time import timed  # noqa: E402

ALLOWANCE = {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2021": 13_000}}


@pytest.mark.parametrize("which", ["w", "m"])
def test_h(which):
    from chk_draw import homes
    from chk_wcarers import carer_homes

    drawn = carer_homes(12, 1) if which == "w" else homes(12, 13, "carer")
    here = timed(which)
    slow = [i for i, _, _ in sorted(here, key=lambda x: -x[1])[:2]]
    reformed = timed(which, ALLOWANCE, slow)

    def main(*job):
        env = {**os.environ, "PYTHONPATH": str(main_tree())}
        return json.loads(subprocess.run([sys.executable, str(HERE / "chk_time.py"), json.dumps(job)], env=env, capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1])

    lines = [f"TIME {which} here {here}", f"TIME {which} main {main(which)}", f"REFORM here {reformed}", f"REFORM main {main(which, ALLOWANCE, slow)}"]
    for i in slow[:1]:
        t = f"HOME {i} " + home_text({"drawn": drawn}, i)
        lines += [t[j:j + 380] for j in range(0, len(t), 380)]
    raise AssertionError("\n" + "\n".join(lines)) from None
