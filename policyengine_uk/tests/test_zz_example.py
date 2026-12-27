"""Throwaway: runs the example of nested-calls.md on main."""
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from chk_cmp import HERE, main_tree  # noqa: E402


def test_example(tmp_path):
    text = (HERE / "zz_nested.md").read_text()
    code = re.search(r"```python\n(.*?)```", text, re.S).group(1)
    (tmp_path / "x.py").write_text(code)
    env = {**os.environ, "PYTHONPATH": str(main_tree())}
    r = subprocess.run([sys.executable, str(tmp_path / "x.py")], env=env, capture_output=True, text=True)
    raise AssertionError("OUT " + r.stdout[-600:] + " ERR " + " ".join(t for t in r.stderr.split("\n") if "Error" in t)[:600]) from None
