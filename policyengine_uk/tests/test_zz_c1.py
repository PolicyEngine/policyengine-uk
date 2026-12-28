PLAN = [("few", ("without", "new", "cured", "change", "without", "new")), ("all", ("without", "new", "cured", "change", "without", "new")), ("savers", ("without", "new", "cured", "change"))]
import time
import pytest
import zz_versions


def test_cost():
    t0, lines = time.time(), []
    for kind, versions in PLAN:
        for v in versions:
            if time.time() - t0 > 960: lines.append(f"COST|{v}|{kind}|no time left"); continue
            lines.append(f"COST|{v}|{kind}|{zz_versions.run(v, 'zz_cost.py', kind)[-400:]}")
    pytest.fail("\n".join(lines), pytrace=False)
