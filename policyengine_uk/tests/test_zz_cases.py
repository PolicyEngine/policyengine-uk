import pytest
from zz_cases import CASES
from zz_trees import run_trees


def test_cases(tmp_path):
    r = run_trees("zz_cases.py", tmp_path)
    off = lambda x, law: round(max(abs(a - b) for a, b in zip(x, law)), 2)
    lines = []
    for name, (_, _, _, law) in CASES.items():
        m, h, n = (r[t][name] for t in ("main", "head", "new"))
        lines.append(f"{'ok ' if off(n, law) < 0.02 else 'OFF'} {name}: main {m} head {h} new {n} LAW {law}")
    pytest.fail("\n".join(lines), pytrace=False)
