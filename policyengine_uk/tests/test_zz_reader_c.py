import importlib.util, sys
from pathlib import Path
import pytest
spec = importlib.util.spec_from_file_location("elh", Path(__file__).with_name("test_exact_limits_hold.py"))
T = importlib.util.module_from_spec(spec); sys.modules["elh"] = T; spec.loader.exec_module(T)
@pytest.mark.parametrize("year", sorted({l.year for l in T.LIMITS}))
def test_flipped(year):
    ls = [l for l in T.LIMITS if l.year == year]
    out = T.wrong_sides(ls, year)
    lines = [f"FLIPPED {year}"]
    for l in ls:
        sides = {s for s, *_ in out.get(l.name, [])}
        new = sorted(sides - T.KNOWN_FAILURES.get(l.name, set()))
        lines.append(f"{'CAUGHT' if new else 'MISSED'} {l.name}: new {new}")
    pytest.fail("\n".join("@@ " + x for x in lines))
