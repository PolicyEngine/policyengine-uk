import json
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import pytest

BASE = "a2129edb9b24202e975a2a9692ef5bcf2a673b82"


def test_homes(tmp_path):
    here = Path(__file__).resolve()
    root = here.parents[2]
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", BASE], check=True)
    old = tmp_path / "base"
    subprocess.run(["git", "worktree", "add", "-q", "--detach", str(old), BASE], check=True)
    results = []
    for tree in (old, root):
        out = tmp_path / f"{tree.name}.json"
        r = subprocess.run(
            [sys.executable, str(here.with_name("zz_homes.py")), str(out)],
            cwd=tree, env={**os.environ, "PYTHONPATH": str(tree)},
            capture_output=True, text=True,
        )
        if r.returncode:
            pytest.fail(f"{tree}\n" + r.stderr[-3000:], pytrace=False)
        results.append(json.loads(out.read_text()))
    sys.path.insert(0, str(here.parent))
    from zz_homes import homes

    every = homes()
    rows = defaultdict(lambda: [0] * 6)
    lines, worst = [], defaultdict(lambda: (0, ""))
    for h, (b, bt), (a, at) in zip(every, results[0]["homes"], results[1]["homes"], strict=True):
        law = h["expected"] + [h["total"]]
        off_b = max(abs(x - y) for x, y in zip(b + [bt], law))
        off_a = max(abs(x - y) for x, y in zip(a + [at], law))
        way = "nearer" if off_a < off_b - 0.02 else "further" if off_a > off_b + 0.02 else "equal"
        row = rows[h["kind"]]
        row[0] += 1
        row[{"nearer": 1, "further": 2, "equal": 3}[way]] += 1
        row[4] += off_b > 0.02
        row[5] += off_a > 0.02
        text = f"{h['method']} {h['year']} {h['council']} {h['kind']} pay {h['pay']}: base {[round(x, 2) for x in b]} new {[round(x, 2) for x in a]} hand {[round(x, 2) for x in h['expected']]}; home {bt:.2f} / {at:.2f} / {h['total']:.2f}"
        move = off_b - off_a
        if abs(move) > abs(worst[way][0]):
            worst[way] = (move, text)
        if way == "further":
            lines.insert(0, f"FURTHER {text}")
        elif off_a > 0.02 and sum(h["kind"] in x for x in lines) < 7:
            lines.append(f"{way.upper()} {text}")
    head = [results[0]["path"], results[1]["path"], f"HOMES {len(every)}", "kind: homes nearer further equal base-off new-off"]
    head += [f"{k}: {v}" for k, v in rows.items()]
    head += [f"SUM {[sum(v[i] for v in rows.values()) for i in range(6)]}"]
    head += [f"MOST {k}: {v[0]:.2f} {v[1]}" for k, v in worst.items()]
    pytest.fail("\n".join(head + lines[:45]), pytrace=False)
