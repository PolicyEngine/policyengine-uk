"""A comparison for a check. Prints its results and fails on purpose."""
import collections, json, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
import zz_owngen as G, zz_ownlaw as L, zz_ownthree as W
def test_own(tmp_path):
    H = G.homes(); X = W.three(tmp_path, H); lines = ["kind n | at the law main pushed now | now against main: nearer(max) further(max) | against pushed: nearer(max) further(max) | right at pushed, wrong now"]
    T = collections.OrderedDict(); ex = []; gr = collections.defaultdict(lambda: [[0, 0], [0, 0]]); grex = []; moved = 0
    for i, h in enumerate(H):
        P = [p for u in h["units"] for p in u]; w = L.law(h["year"], h["region"] == "LONDON", P, h["s"]); a, b, c = (X[v][i] for v in ("main", "pushed", "now"))
        t = T.setdefault(h["kind"], collections.Counter()); t["n"] += 1; d = [abs(x[0] - w["loan"]) for x in (a, b, c)]
        for v, e in zip("mpw", d): t[v] += e < .5
        for v, e in (("M", d[0]), ("P", d[1])):
            z = d[2] - e
            if abs(z) > .5: q = v + ("+" if z < 0 else "-"); t[q] += 1; t[q + "x"] = max(t[q + "x"], round(abs(z)))
        bad = d[1] < .5 <= d[2]; t["bad"] += bad
        if bad or d[2] > d[0] + .5 or (not h["rare"] and d[2] > .5): ex.append((bad, d[2] > d[0] + .5, h["kind"], h["year"], h["tenure"], h["married"], [[{k: v for k, v in p.items() if k not in ("in_HE", "travel_grant_clinical_placement", "travel_grant_income_assessed_support", "travel_grant_eligible_expenses")} for p in u] for u in h["units"]], a[:2] + a[5:], b[:2] + b[5:], c[:2] + c[5:], w))
        for k, j in (("travel", 2), ("pla", 3), ("ccg", 4)):
            if k in w:
                e = [abs(x[j] - w[k]) for x in (a, b, c)]; g = gr[h["kind"], k]
                for o in (0, 1):
                    if abs(e[2] - e[o]) > 1.5: g[o][e[2] > e[o]] += 1; g[o].append(round(e[2] - e[o])) 
                if e[2] > min(e[0], e[1]) + 1.5: grex.append((k, h["kind"], h["year"], [[p["age"] for p in u] for u in h["units"]], [x[j] for x in (a, b, c)], w[k]))
    for tag, ks in (("ORDINARY", G.ORD), ("RARE", G.RARE)):
        s = collections.Counter()
        for k in ks:
            t = T[k]; lines.append(f"{k} {t['n']} | {t['m']} {t['p']} {t['w']} | M +{t['M+']}({t['M+x']}) -{t['M-']}({t['M-x']}) | P +{t['P+']}({t['P+x']}) -{t['P-']}({t['P-x']}) | {t['bad']}")
            s.update({q: v for q, v in t.items() if not q.endswith("x")})
        lines.append(f"TOTAL {tag} {dict(s)}")
    for k in ("travel", "pla", "ccg"):
        for o, nm in ((0, "main"), (1, "pushed")):
            for tag, ks in (("ordinary", G.ORD), ("rare", G.RARE)):
                g = [(q, gr[q, k][o]) for q in ks if (q, k) in gr]
                lines.append(f"GRANT {k} against {nm} {tag}: nearer {sum(x[0] for _, x in g)} most {min([0] + [y for _, x in g for y in x[2:]])}, further {sum(x[1] for _, x in g)} most {max([0] + [y for _, x in g for y in x[2:]])}; further in " + ", ".join(f"{q} {x[1]} (most {max(x[2:])})" for q, x in g if x[1]))
    seen = collections.Counter()
    for e in sorted(ex, key=lambda e: (not e[0], not e[1])):
        seen[e[2]] += 1
        if seen[e[2]] <= 1 and e[2] not in G.RARE: lines.append(json.dumps(e)[:900].replace("employment_income", "pay").replace("savings_interest_income", "int").replace("personal_pension_contributions", "pen"))
    seen = collections.Counter()
    for e in grex:
        seen[e[:2]] += 1
        if False: lines.append("G " + json.dumps(e))
    pytest.fail("\n".join(lines), pytrace=False)
