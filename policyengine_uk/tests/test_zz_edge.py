import zz_versions


def test_edge():
    a = zz_versions.run("change", "zz_edge.py").splitlines()
    b = zz_versions.run("new", "zz_edge.py").splitlines()
    lines = [f"EDGE|{a[0]}|{b[0]}|{len(a)} {len(b)}"]
    for x, y in zip(a[1:], b[1:]):
        if x == y:
            lines.append(f"EDGE|same|{x[:1500]}")
        else:
            lines += [f"EDGE|CHANGE|{x[:1500]}", f"EDGE|NEW|{y[:1500]}"]
    import pytest
    pytest.fail("\n".join(lines), pytrace=False)
