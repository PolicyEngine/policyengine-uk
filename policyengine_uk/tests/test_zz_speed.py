"""Throwaway: prints what it finds and fails on purpose."""
import fcntl
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
MAIN = "6c0385914294ec17b1383a657db6980a1acd464f"


def git(*a, **k):
    return subprocess.run(["git", "-C", str(ROOT), *a], check=True, capture_output=True, **k).stdout


def trees():
    """main; here; main with #3721; here with #3721."""
    top = Path(tempfile.gettempdir()) / "zz_trees"
    top.mkdir(exist_ok=True)
    with open(top / "lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (top / "done").exists():
            git("fetch", "--quiet", "--depth=1", "origin", MAIN)
            for name in ("main", "main+"):
                git("worktree", "add", "--quiet", "--detach", str(top / name), MAIN)
            for name in ("here", "here+"):
                (top / f"{name}_").mkdir()
                subprocess.run(["cp", "-R", str(ROOT / "policyengine_uk"), str(top / f"{name}_" / "policyengine_uk")], check=True)
            for tree in (top / "main+", top / "here+_"):
                subprocess.run(["cp", "-R", str(HERE / "zz_3721") + "/.", str(tree)], check=True)
            (top / "done").write_text("x")
    return {"main": top / "main", "here": top / "here_", "main+": top / "main+", "here+": top / "here+_"}


@pytest.mark.parametrize("which", ["worst", "ordinary", "uc", "scot"])
@pytest.mark.parametrize("pair", ["", "+"], ids=["alone", "joined"])
def test_speed(which, pair):
    paths, rows = trees(), {}
    for tree in ("main" + pair, "here" + pair):
        out = tempfile.mktemp()
        env = {**os.environ, "PYTHONPATH": str(paths[tree])}
        r = subprocess.run([sys.executable, str(HERE / "zz_speed.py"), which, out, "480"], env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-1500:]
        rows[tree[:4]] = json.load(open(out))
        assert str(paths[tree]) in rows[tree[:4]].pop("origin")
    lines, bad = [], []
    for key, a in rows["main"].items():
        if key not in rows["here"]:
            bad.append("NOT REACHED " + key)
            continue
        b = rows["here"][key]
        ratio, slow, more = b[0] / a[0], b[3] / a[3], b[1] - a[1]
        text = f"{key} s {a[0]}>{b[0]} x{ratio:.1f} r {a[3]}>{b[3]} x{slow:.1f} d {a[1]}>{b[1]} {more:+d} net {a[2]}>{b[2]}"
        lines.append((max(ratio, slow), more, text, key))
        if ratio > 2 or slow > 2 or more > 0:
            bad.append(text)
    for year in ("2019", "2020", "2021"):
        mine = [x for x in lines if x[3].endswith(year)]
        if not mine:
            continue
        bad.append(f"MOST {which}{pair} {year}: ratio {max(x[0] for x in mine):.2f} more calls {max(x[1] for x in mine)} deepest " + max(mine, key=lambda x: int(x[2].split(" d ")[1].split(">")[1].split()[0]))[2])
    show = [x[2] for x in sorted(lines, reverse=True)[:8]]
    raise AssertionError("\n" + "\n".join(["BAD-OR-MOST", *bad[-30:], "SLOWEST", *show]))
