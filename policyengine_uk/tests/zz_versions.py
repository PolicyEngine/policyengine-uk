"""Throwaway: lays out other versions of the model beside this one."""
import fcntl, json, os, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def tree(name):
    if name == "new":
        return ROOT
    place = Path(f"/tmp/zz_{name}")
    lock = open("/tmp/zz_lock", "w")
    fcntl.flock(lock, fcntl.LOCK_EX)
    if not place.exists():
        shutil.copytree(ROOT / "policyengine_uk", place / "policyengine_uk", ignore=shutil.ignore_patterns("__pycache__", "tests"))
        for f in ("pyproject.toml",):
            shutil.copy(ROOT / f, place / f)
        for path, text in json.loads((HERE / "zz_variants.json").read_text())[name].items():
            if text is None:
                (place / path).unlink()
            else:
                (place / path).write_text(text)
    return place


def run(name, script, *args, timeout=1100):
    env = {**os.environ, "PYTHONPATH": f"{tree(name)}:{HERE}"}
    r = subprocess.run([sys.executable, "-W", "ignore", str(HERE / script), *map(str, args)], env=env, cwd="/tmp", capture_output=True, text=True, timeout=timeout)
    return r.stdout.strip() if r.returncode == 0 else r.stdout.strip() + "ERROR " + r.stderr[-600:]
