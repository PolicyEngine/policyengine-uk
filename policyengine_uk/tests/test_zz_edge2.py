import hashlib
import pytest
import zz_versions


@pytest.mark.parametrize("script", ["zz_edge.py", "zz_edge2.py"])
def test_edge(script):
    got = {v: zz_versions.run(v, script).splitlines() for v in ("change", "new", "cured")}
    lines = [f"EDGE|{script}|{[(k, v[0], len(v)) for k, v in got.items()]}"]
    a = got["change"]
    for i, x in enumerate(a[1:], 1):
        marks = {v: got[v][i] == x if i < len(got[v]) else None for v in ("new", "cured")}
        lines.append(f"EDGE|{script}|{x.split(' ; ')[0]}|same as CHANGE: {marks}|{hashlib.sha256(x.encode()).hexdigest()[:8]}|{len(x)} characters")
        if not all(marks.values()):
            for v in ("change", "new", "cured"):
                lines += [f"EDGE|{script}|  {v}: {part[:900]}" for part in (got[v][i].split(" ; ") if i < len(got[v]) else [])]
        elif "RAISES" in x:
            lines.append(f"EDGE|{script}|  {x[:300]}")
    pytest.fail("\n".join(lines), pytrace=False)
