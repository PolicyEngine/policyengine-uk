"""Throwaway comparison for a review: this commit against main. Not for merging."""
import collections, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
import numpy as np
import pytest

MAIN = "e4b2d01583b283ab41b88f80e0455423a1857df0"
ROOT = Path(__file__).resolve().parents[2]
T = "tax_free_childcare"
F = "forgoes_universal_credit_for_tax_free_childcare"


def close(b, n):
    d = date(b.year + n + ((b.month, b.day) >= (9, 1)), 9, 1)
    return d + timedelta((5 - d.weekday()) % 7)


def opening(b, dis):
    if b >= date(2013, 9, 1) or (dis and close(b, 16) >= date(2017, 4, 21)): return date(2017, 4, 21)
    for t, o in ((date(2013, 4, 1), date(2017, 7, 14)), (date(2011, 11, 24), date(2017, 11, 24)), (date(2009, 1, 15), date(2018, 1, 15))):
        if b >= t: return o
    return date(2018, 2, 14)


def share(b, dis, first, year, std):
    s, e = date(year, 4, 6), date(year + 1, 4, 5)
    a = s if b >= opening(b, dis) else max(s, first)
    return max((min(close(b, 16 if dis else std), e) - a).days + 1, 0) / ((e - s).days + 1)


def test_table(tmp_path):
    base = tmp_path / "main"
    if subprocess.run(["git", "cat-file", "-e", MAIN], cwd=ROOT).returncode:
        subprocess.run(["git", "fetch", "--quiet", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", MAIN], cwd=ROOT, check=True)
    subprocess.run(["git", "worktree", "add", "--quiet", "--detach", str(base), MAIN], cwd=ROOT, check=True)
    worker = tmp_path / "worker.py"
    worker.write_text((ROOT / "policyengine_uk/tests/zz_q1_worker.py").read_text())
    groups = ["2015,2016,2017,2018", "2019,2020,2021,2022", "2023,2024,2025,2026", "2027,2028,2029,2030"]
    def go(j):
        tag, tree, i = j
        env = dict(os.environ, PYTHONPATH=str(tree), OMP_NUM_THREADS="1")
        w = subprocess.run([sys.executable, "-c", "import policyengine_uk;print(policyengine_uk.__file__)"], cwd=tree, env=env, capture_output=True, text=True).stdout.strip()
        assert w.startswith(str(tree)), w
        r = subprocess.run([sys.executable, str(worker), str(tmp_path / f"{tag}{i}"), groups[i], tag], cwd=tree, env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-1500:]
    with ThreadPoolExecutor(4) as ex: list(ex.map(go, [(t, d, i) for i in range(4) for t, d in (("head", ROOT), ("main", base))]))
    N, M, meta = {}, {}, {}
    for i in range(4):
        N.update(np.load(tmp_path / f"head{i}.npz")); M.update(np.load(tmp_path / f"main{i}.npz")); meta.update(json.load(open(tmp_path / f"head{i}.json")))
    L, c, down, off, odd, short = [], collections.Counter(), [], [], [], []
    short_main = collections.Counter()
    for y_, homes in meta.items():
        y = int(y_)
        bus = [(h, u) for h, x in enumerate(homes) for u in range(len(x["units"]))]
        ppl = [(h, u, i) for h, x in enumerate(homes) for u, v in enumerate(x["units"]) for i in range(len(v["people"]))]
        bpos = {k: n for n, k in enumerate(bus)}
        c["homes"] += len(homes); c["families"] += len(bus)
        for mode in ("none", "entered", "earlier", "one", "reform", "reformnone"):
            n, m = ({v: D[f"{y}|{mode}|{v}"] for v in [k.split("|")[2] for k in D if k.startswith(f"{y}|{mode}|")]} for D in (N, M))
            for v in n:
                k = int((abs(n[v] - m[v]) > .01).sum())
                if k: c[f"{mode} moved {v}"] += k
            if mode == "earlier":
                for v in n: c["earlier differs from none"] += int((abs(n[v] - N[f"{y}|none|{v}"]) > .01).sum())
            rf = mode.startswith("reform"); rate, sc, dc, std = (.3, 3000, 5000, 12) if rf else (.2, 2000, 4000, 11)
            kids, first = [], {}
            for k, (h, u, i) in enumerate(ppl):
                p = homes[h]["units"][u]["people"][i]
                if p["is_parent"]: continue
                d = p["date_of_birth"]; b = date(d // 10000, d // 100 % 100, d % 100)
                paid = any(n[v][k] > 0 for v in ("dla", "pip", "armed_forces_independence_payment", "child_disability_payment", "adult_disability_payment"))
                dis = bool(paid or p.get("is_blind") or p.get("is_disabled_for_benefits"))
                kids.append((k, h, u, b, dis, p, paid)); first[h] = min(first.get(h, date(9999, 1, 1)), max(opening(b, dis), b))
            wo = collections.Counter()
            for k, h, u, b, dis, p, paid in kids:
                s = share(b, dis, first[h], y, std); q = homes[h]["units"][u]["q"]
                ent = q if mode in ("entered", "reform") else ((q if u == 0 and h % 2 == 0 else 0) if mode == "one" else None)
                f = s if ent is None else min(s, min(max(ent, 0), 4) / 4)
                right = f * min(rate * max(p["childcare_expenses"], 0), dc if dis else sc)
                e = n[T + "_eligible"][bpos[h, u]]; ew = n[T + "_eligible_without_universal_credit"][bpos[h, u]]
                c[f"{mode} children"] += 1
                a, z = abs(n[T][k] - e * right) > .02, abs(m[T][k] - m[T + "_eligible"][bpos[h, u]] * right) > .02
                c[f"{mode} topup off law head"] += a; c[f"{mode} topup off law main"] += z
                c[f"{mode} weighed off law head"] += abs(n[T + "_without_universal_credit"][k] - ew * right) > .02
                if a: off.append(f"OFF {y} {mode} h{h} born {b} dis {dis} ent {ent} main {m[T][k]:.2f} head {n[T][k]:.2f} law {e*right:.2f}")
                if n[T][k] < m[T][k] - .01: c[f"{mode} child topup DOWN"] += 1
                if abs(n[T][k] - m[T][k]) > .01 and not paid and mode in ("none", "reformnone"): c[f"{mode} moved child without a paid benefit"] += 1
            for h, x in enumerate(homes):
                a, z = m["household_net_income"][h], n["household_net_income"][h]
                fam = lambda D, v, per=0: round(sum(D[v][k] for k, w in enumerate(ppl if per else bus) if w[0] == h))
                desc = lambda: f"{y} {mode} h{h} {x['region'][:9]} stu {[int(v['student']) for v in x['units']]} q {[v['q'] for v in x['units']]} net {a:.0f}->{z:.0f} tfc {fam(m,T,1)}->{fam(n,T,1)} uc {fam(m,'universal_credit')}->{fam(n,'universal_credit')} grant {fam(m,'childcare_grant',1)}->{fam(n,'childcare_grant',1)} ctr {fam(m,'council_tax_benefit')}->{fam(n,'council_tax_benefit')}"
                if z > a + .01: c[f"{mode} homes better"] += 1
                if z < a - .01: c[f"{mode} homes WORSE"] += 1; down.append("DOWN " + desc())
                choice = [int(n[F][bpos[h, u]] != m[F][bpos[h, u]]) for u in range(len(x["units"]))]
                if any(choice): c[f"{mode} homes choice changed"] += 1; odd.append("CHOICE " + desc())
                if mode in ("none", "entered") and len(x["units"]) == 1:
                    o = [N[f"{y}|{mode}-{w}|household_net_income"][h] for w in ("uconly", "tfconly")]
                    c[f"{mode} single homes"] += 1; both = all(N[f"{y}|{mode}-{w}|{v}"][bpos[h, 0]] > 0 for w, v in (("uconly", "universal_credit"), ("tfconly", T + "_eligible")))
                    c[f"{mode} single homes with a choice"] += both
                    if both:
                        g1, g0 = max(o) - z, max(o) - a
                        if g1 > 1: c[f"{mode} head not best"] += 1; short.append(f"NOTBEST {desc()} uconly {o[0]:.0f} tfconly {o[1]:.0f}")
                        if g0 > 1: c[f"{mode} main not best"] += 1
                        if g1 > g0 + 1: c[f"{mode} head further from best than main"] += 1
    s = json.dumps(dict(sorted(c.items())), default=int); L += [s[i:i + 390] for i in range(0, len(s), 390)]
    L += off[:6]; L += [d for d in down if " none" in d or " entered" in d][:20] + [d for d in down if " reform" in d][:6] + odd[:12] + short[:10]
    pytest.fail("\n".join(x[:395] for x in L), pytrace=False)
