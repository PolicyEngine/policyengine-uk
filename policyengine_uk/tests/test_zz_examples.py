import json, os, subprocess, sys
from pathlib import Path
import pytest
H = Path(__file__).parent; MAIN = "382c7826fe0f1920923489c96332cdee66cb1379"
def test_examples(tmp_path):
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", MAIN], check=True)
    subprocess.run(["git", "worktree", "add", "-q", "--detach", str(tmp_path / "main"), MAIN], check=True)
    jobs = {}
    for v, path in (("main", tmp_path / "main"), ("new", H.parents[1])):
        for mode in ("examples", "everything"):
            jobs[v, mode] = subprocess.Popen([sys.executable, str(H / "zz_examples.py"), mode, str(tmp_path / f"{v}{mode}")], env={**os.environ, "PYTHONPATH": str(path)}, cwd=tmp_path, stderr=subprocess.PIPE)
    for k, p in jobs.items():
        e = p.communicate()[1]; assert p.returncode == 0, (k, e.decode()[-1500:])
    L = lambda n: json.loads((tmp_path / n).read_text())
    a, b = L("mainexamples"), L("newexamples"); assert "/main/" in a["where"] and "/main/" not in b["where"]
    lines = ["household: main income, loan, PLA, CCG, net | new"] + [f"{k}: {a['res'][k]} | {b['res'][k]}" for k in a["res"]]
    x, y = L("maineverything"), L("neweverything")
    moved = {}
    for k in x:
        if k in y and x[k] != y[k]: moved.setdefault(k.split("@")[0], []).append(k.split("@")[1])
    lines.append(f"yearly variables compared {len({k.split('@')[0] for k in x})}, only new: {sorted({k.split('@')[0] for k in y if k not in x})}")
    t = " ".join(sorted(moved)); lines += [t[i:i + 380] for i in range(0, len(t), 380)]
    lines.append("errors " + " ".join(sorted({k for k in y if isinstance(y[k], str) and x.get(k) != y[k]}))[:380])
    pytest.fail("\n".join(lines), pytrace=False)
