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
    got = {}
    for name, tree, state in (("base", base, "on"), ("on", root, "on"), ("off", root, "off")):
        out = tmp_path / f"{name}.npz"
        subprocess.run([sys.executable, str(script), str(year), state, str(out)], check=True, cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(tree)})
        got[name] = dict(np.load(out))
        assert str(got[name].pop("zz_file")).startswith(str(tree) + "/")
    failed = {k: set(v.pop("zz_failed")) for k, v in got.items()}
    base, on, off = got["base"], got["on"], got["off"]
    lines = [
        f"@ {year}: {len(base)} variables on the base, {len(off)} on the join; failed {[len(failed[k]) for k in got]}, sets equal {failed['base'] == failed['off'] == failed['on']}",
        f"names only on one side: {sorted(set(base) ^ set(off))}",
        f"people {len(on['age'])}, homes {len(on['household_net_income'])}, net pay contributors {int((on['employee_pension_contributions'] > 0).sum())}",
    ]
    same = lambda a, b: a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()
    lines.append(f"OFF against base, differ: {[k for k in base if k in off and not same(base[k], off[k])]}")
    moved = [k for k in base if k in on and not same(base[k], on[k])]
    for k in moved:
        if on[k].dtype.kind in "fi":
            d = on[k].astype(float) - base[k].astype(float)
            lines.append(f"ON {k}: {(d > 0).sum()} up, {(d < 0).sum()} down, [{np.nanmin(d):.2f}, {np.nanmax(d):.2f}]")
        else:
            lines.append(f"ON {k}: {(on[k] != base[k]).sum()} changed")
    pay = on["low_earners_pension_payment"]
    net = on["household_net_income"].astype(float) - base["household_net_income"].astype(float)
    lines.append(f"PAYMENT {(pay > 0).sum()} people, max {pay.max():.2f}, sum {pay.sum():.2f}, off sum {off['low_earners_pension_payment'].sum():.2f}; homes gaining {(net > 0.005).sum()}, losing {(net < 0).sum()}")
    raise AssertionError("\n".join(lines))
