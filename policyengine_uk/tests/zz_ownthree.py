import json, os, subprocess, sys
from pathlib import Path
H = Path(__file__).parent
MAIN, PUSHED = "753f659b9751dbd38ac4424806da0ba2be62cc20", "56335f1d8dcbb422ec7079c1ddf57c29db22e928"
def three(tmp, todo):
    """The same homes on main, the pushed commit and the files."""
    for n, c in (("main", MAIN), ("pushed", PUSHED)):
        subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", c], check=True)
        subprocess.run(["git", "worktree", "add", "-q", "--detach", str(tmp / n), c], check=True)
    f = tmp / "in.json"; f.write_text(json.dumps(todo)); jobs = {}
    for n, p in (("main", tmp / "main"), ("pushed", tmp / "pushed"), ("now", H.parents[1])):
        jobs[n] = subprocess.Popen([sys.executable, str(H / "zz_ownrun.py"), str(f), str(tmp / f"{n}.json")], env={**os.environ, "PYTHONPATH": str(p)}, cwd=tmp, stderr=subprocess.PIPE)
    out = {}
    for n, j in jobs.items():
        e = j.communicate()[1]; assert j.returncode == 0, n + e.decode()[-1800:]
        d = json.loads((tmp / f"{n}.json").read_text()); assert (f"/{n}/" in d["where"]) == (n != "now"), d["where"]; out[n] = d["res"]
    return out
