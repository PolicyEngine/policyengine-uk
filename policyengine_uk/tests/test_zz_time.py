"""Throwaway timing, not for merging."""

import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

SIZES = (20000, )
REPS = 1
LIMIT = 700
MODES = 'fresh,reuse'.split(",")


def test_time(tmp_path):
    start, lines = time.time(), []

    def run(*args):
        try:
            r = subprocess.run(
                [sys.executable, "-W", "ignore", str(Path(__file__).with_name("zz_time.py")), *map(str, args)],
                capture_output=True, text=True, timeout=max(5, 1060 - (time.time() - start)),
            )
        except subprocess.TimeoutExpired as late:
            return {"late": [x[3:] for x in (late.stdout or b"").decode().split("\n") if x.startswith("##")]}
        if r.returncode:
            return {"rc": r.returncode, "err": r.stderr[-300:].replace("\n", " | ")}
        got = [x for x in r.stdout.split("\n") if x.startswith("@@")]
        return json.loads(got[0][2:]) if got else {}

    small = tmp_path / "small.h5"
    lines.append(str(run("make", small, 50)))
    lines.append(f"cpus {os.cpu_count()}")
    for size in SIZES:
        path = tmp_path / f"h{size}.h5"
        run("make", path, size)
        lines.append(f"size {size} file {path.stat().st_size // 1024} kB")
        for rep in range(REPS):
            for mode in MODES:
                if mode in ("parts", "stages") and rep:
                    continue
                if time.time() - start > LIMIT:
                    lines.append("out of time")
                    continue
                r = run(mode, path, small)
                if "uses" in r:
                    r["uses"] = [[round(x, 2) for x in u[:3]] + [u[3], u[4]] for u in r["uses"]]
                    sums = str([u[3:] for u in r["uses"]])
                    r["uses"] = [u[:3] for u in r["uses"]]
                    r["sums"] = __import__("hashlib").sha1(sums.encode()).hexdigest()[:8]
                text = f"{size} {mode} " + json.dumps(r)
                lines += [text[i:i + 380] for i in range(0, len(text), 380)]
    pytest.fail("\n".join("E  " + x for x in lines), pytrace=False)
