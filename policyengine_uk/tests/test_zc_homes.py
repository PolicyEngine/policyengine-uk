import json
import os
import subprocess
import sys
from collections import Counter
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
        r = subprocess.run([sys.executable, str(here.with_name("zc_homes.py")), str(out)], cwd=tree,
                           env={**os.environ, "PYTHONPATH": str(tree)}, capture_output=True, text=True)
        if r.returncode:
            pytest.fail(f"{tree}\n" + r.stderr[-3000:], pytrace=False)
        results.append(json.loads(out.read_text()))
    sys.path.insert(0, str(here.parent))
    from zc_homes import by_hand, homes

    scales = {(y, k): (t, a) for y, k, t, a in results[1]["scales"]}
    count, lines, biggest, hb = Counter(), {"FURTHER": [], "OFF": [], "TAG": []}, (0, ""), 0
    for h, b, a in zip(homes(), results[0]["homes"], results[1]["homes"], strict=True):
        if a is None or b is None:
            count.update([f"stopped base {b is None} now {a is None}"])
            continue
        award, cut = by_hand(h, scales)
        hb += any(abs(x - y) > 0.01 for x, y in zip(b[2], a[2]))
        off = [max(abs(x - y) for x, y in zip(m[0] + m[1], award + cut)) for m in (b, a)]
        each = [[abs(x - y) for x, y in zip(m[0], award)] for m in (b, a)]
        worse = any(y > x + 0.03 for x, y in zip(*each))
        way = "nearer" if off[1] < off[0] - 0.03 else "further" if off[1] > off[0] + 0.03 else "same"
        count.update([way, f"off base {off[0] > 0.03}", f"off now {off[1] > 0.03}", f"a claim worse {worse}"])
        short = lambda v: [round(x, 2) for x in v]
        who = [(r["f"], r["role"][0], r["age"], "L" * r["liable"] + "s" * bool(r.get("spouse")) + "U" * bool(r["student"]) + "T" * bool(r.get("training")) + "P" * bool(r.get("lodger")) + "R" * bool(r.get("relative")), round(r["pay"], 2)) for r in h["rows"]]
        text = f"{h['n']} {h['spec'][0]} {h['spec'][1][:7]} {h['method']} bill {h['bill']} {sorted(h['tags'])} b{short(b[0])} n{short(a[0])} h{short(award)} cuts n{short(a[1])} h{short(cut)} live {[x['lives'][0] for x in h['fams']]} {who}".replace("'", "")
        if off[1] > 0.03:
            count.update([f"off now, tags {sorted(h['tags'])}"])
        if way == "further" or worse:
            lines["FURTHER"].append(f"FURTHER {off[0]:.2f}>{off[1]:.2f} " + text)
        elif off[1] > 0.03:
            lines["TAG" if h["tags"] else "OFF"].append(f"OFF {off[0]:.2f}>{off[1]:.2f} " + text)
        if off[0] - off[1] > biggest[0]:
            biggest = (off[0] - off[1], text)
    head = [f"HOMES {sum(count[w] for w in ('nearer', 'further', 'same'))}", f"HB changed {hb}", str(biggest)]
    head += [f"{k}: {v}" for k, v in sorted(count.items())] + [f"{k} {len(v)}" for k, v in lines.items()]
    head += [str(results[1]["scales"])] + [str(x) for m in results for x in m.get("stops", [])]
    pytest.fail("\n".join(head + lines["FURTHER"][:22] + lines["OFF"][:28] + lines["TAG"][:6]), pytrace=False)
