from collections import Counter
import pytest
from zz_trees import run_trees


def test_sweep(tmp_path):
    r = run_trees("zz_sweep.py", tmp_path)
    lines = []
    stop = lambda x: isinstance(x, str)
    for other in ("head", "new"):
        new, gone, one_family, n, both = {}, Counter(), Counter(), 0, 0
        for home, values in r["main"].items():
            for key, x in values.items():
                y = r[other][home].get(key, "STOP: no such variable")
                v, year = key.split("|"); n += 1
                if stop(y) and not stop(x): new.setdefault((v, y[:140]), []).append((home, year))
                if stop(x) and not stop(y): gone[v] += 1
                both += stop(x) and stop(y)
                if "one family" in home and not stop(x) and not stop(y) and x != y: one_family[(v, home)] += 1
        lines.append(f"## {other}: {n} answers, stopped on both {both}, new stops {sum(map(len, new.values()))}, stops ended {sum(gone.values())} {dict(gone)}, one-family homes changed {dict(one_family)}")
        for (v, msg), where in list(new.items())[:14]:
            lines.append(f"{v}: {len(where)} years {sorted({w[1] for w in where})} homes {sorted({w[0] for w in where})[:9]} {msg}")
    pytest.fail("\n".join(lines), pytrace=False)
