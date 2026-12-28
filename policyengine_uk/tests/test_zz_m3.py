import json
import pytest
import zz_versions

JOBS = [(2026, p, 21, r, "short") for p in (4, 9) for r in ("rate", "pa", "ma")] + [(2022, 3, 14, r, "choice") for r in ("rate", "pa", "ma")]


@pytest.mark.parametrize("year,part,parts,reform,mode", JOBS)
def test_mine(year, part, parts, reform, mode):
    out = {}
    for v in ("new", "change"):
        text = zz_versions.run(v, "zz_mine.py", year, part, parts, reform, mode)
        if "RESULT" not in text:
            pytest.fail(f"MINE|{year}.{part}/{parts}|{reform}|{v} BROKE {text[-500:]}", pytrace=False)
        out[v] = json.loads(text.split("RESULT")[1])
    a, b = out["change"], out["new"]
    A, B = a["bits"], b["bits"]
    diff = [k for k in A if k in B and A[k] != B[k]]
    amounts = {v: [(i, x, y) for i, (x, y) in enumerate(zip(a["got"][v], b["got"][v])) if x != y][:3] for v in a["got"]}
    amounts = {k: v for k, v in amounts.items() if v}
    pytest.fail(f"MINE|{year}.{part}/{parts}|{reform}|{mode}|{len(set(A) & set(B))} values|{len(diff)} differ {diff[:6]}|only CHANGE {sorted(set(A) - set(B))[:4]}|only NEW {sorted(set(B) - set(A))[:4]}|{amounts}|CHANGE {a['note']}|NEW {b['note']}", pytrace=False)
