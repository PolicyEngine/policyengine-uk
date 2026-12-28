"""Throwaway: 300 made-up homes on the base and on the join, every variable compared."""
import fcntl
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

BASE = "27a6b0f8ffd5ffb303eaf8357c525e35ccaa5865"
NEW = {"low_earners_pension_payment", "community_investment_tax_relief"}
HERE = Path(__file__).resolve()


@pytest.mark.parametrize("year", [2022, 2024, 2025, 2026, 2028, 2030])
def test_moves(year, tmp_path):
    root = HERE.parents[2]
    base = tmp_path / "base"
    with open("/tmp/zz.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", BASE], check=True, cwd=root)
        subprocess.run(["git", "worktree", "add", "-q", "--detach", str(base), BASE], check=True, cwd=root)
    script = tmp_path / "zz_homes.py"
    shutil.copy(HERE.with_name("zz_homes.py"), script)
    # The switch turned off in the file itself, so that nothing here is a reform.
    without = tmp_path / "without"
    shutil.copytree(root / "policyengine_uk", without / "policyengine_uk")
    switch = without / "policyengine_uk/parameters/gov/hmrc/pensions/low_earners_pension_payment/in_effect.yaml"
    text = switch.read_text()
    assert text.count(": true") == 1
    switch.write_text(text.replace(": true", ": false"))
    got = {}
    for name, tree, state in (("base", base, "on"), ("on", root, "on"), ("off", without, "on")):
        out = tmp_path / f"{name}.npz"
        subprocess.run([sys.executable, str(script), str(year), state, str(out)], check=True, cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(tree)})
        got[name] = dict(np.load(out))
        assert str(got[name].pop("zz_file")).startswith(str(tree) + "/")
    failed = {k: set(v.pop("zz_failed")) for k, v in got.items()}
    base, on, off = got["base"], got["on"], got["off"]
    same = lambda a, b: a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()
    moved = []
    for k in [k for k in base if not same(base[k], on[k])]:
        d = on[k].astype(float) - base[k].astype(float)
        moved.append(f"{k} {(d > 0).sum()}+ {(d < 0).sum()}- [{np.nanmin(d):.2f}, {np.nanmax(d):.2f}]")
    pay = on["low_earners_pension_payment"]
    net = on["household_net_income"].astype(float) - base["household_net_income"].astype(float)
    lines = [
        f"@{year} {len(base)} variables, new {sorted(set(on) - set(base))}, gone {sorted(set(base) - set(on))}, not worked out {sorted(failed['base'])} equal {failed['base'] == failed['off'] == failed['on']}",
        f"people {len(on['age'])} homes {len(net)} contributors {(on['employee_pension_contributions'] > 0).sum()} OFF differs in {[k for k in base if not same(base[k], off[k])]}, its payments {off['low_earners_pension_payment'].sum():.2f}",
        f"ON paid {(pay > 0).sum()} people max {pay.max():.2f} sum {pay.sum():.2f}; homes up {(net > 0).sum()} down {(net < 0).sum()} most {net.max():.2f}",
        *("MOVED " + "; ".join(moved[i : i + 4]) for i in range(0, len(moved), 4)),
    ]
    raise AssertionError("\n".join(lines))
