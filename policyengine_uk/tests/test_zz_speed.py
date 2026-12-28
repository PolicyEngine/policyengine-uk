import json, os, subprocess, sys, tempfile
from pathlib import Path
import pytest
HERE = Path(__file__).parent
TREES = {"main now": "da0635c1656014bc82620012f48a241d198f4cfe", "its base of 25 December": "05d7281a526036ad44a6f16dd4b02bc9aeec150d", "pull request 27a17067": "27a17067abea0d2b768917eeee4d22d3eea7e08e"}


def test_speed():
    lines = []
    for name, commit in {"joined and repaired": None, **TREES}.items():
        where = str(HERE.parents[1])
        if commit:
            where = tempfile.mkdtemp()
            subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", commit], check=True)
            subprocess.run(["git", "--work-tree", where, "checkout", "-q", commit, "--", "."], check=True, env={**os.environ, "GIT_INDEX_FILE": where + "/.idx"})
        out = tempfile.mktemp()
        r = subprocess.run([sys.executable, str(HERE / "zz_speed.py"), out], cwd=where, env={**os.environ, "PYTHONPATH": where}, capture_output=True, text=True)
        lines.append(f"{name}: " + (open(out).read() if r.returncode == 0 else r.stderr[-350:]))
    pytest.fail("\n".join(lines), pytrace=False)
