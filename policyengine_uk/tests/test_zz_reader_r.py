"""Throwaway comparison of two trees. Not for merging."""
import os, pickle, time, subprocess, sys, pathlib
from collections import defaultdict
import numpy as np
import pytest
HERE = pathlib.Path(__file__).parent; ROOT = HERE.parent.parent
MAIN = "3e1d734e204a40e327b9eda004c1a53c8058f0fa"


ORDER = [2019, 2022, 2026, 2021, 2016, 2024, 2018, 2020, 2015, 2025, 2023, 2017]
LIMIT, COUNT = 1020, 100


def trees(t):
    m = t / "main"
    subprocess.run(["git", "fetch", "--quiet", "--depth", "1", "origin", MAIN], cwd=ROOT, check=False)
    m.mkdir(); subprocess.run(f"git -C {ROOT} archive {MAIN} policyengine_uk | tar -x -C {m}", shell=True, check=True)
    return {"main": m, "new": ROOT}


def launch(t, tree, name, what, count, n):
    return subprocess.Popen([sys.executable, str(HERE / "zz_reader_driver.py"), str(t / f"{name}{what}.pkl"), what, str(count), str(n)], cwd=t, env={**os.environ, "PYTHONPATH": str(tree)}, stdout=subprocess.DEVNULL, stderr=open(t / f"{name}{what}.err", "w"))


def chop(lines): return "\n".join(x[i:i + 390] for x in lines for i in range(0, len(x), 390))


def gaps(a, b):
    for k in a:
        d = b[k] - a[k]
        for h in np.flatnonzero(np.abs(d) > 0.02): yield k[0], k[1], int(h), float(d[h])


def test_drawn(tmp_path):
    T0 = time.time(); tr = trees(tmp_path); jobs = [(s, k) for s in ORDER for k in ("main", "new")]; live = []; L = []
    while (jobs or live) and time.time() - T0 < LIMIT:
        live = [p for p in live if p.poll() is None]
        while jobs and len(live) < 4:
            s, k = jobs.pop(0); live.append(launch(tmp_path, tr[k], k, str(s), COUNT, 3))
        time.sleep(2)
    for p in live: p.kill()
    m, n = {}, {}
    for s in ORDER:
        fs = [tmp_path / f"{k}{s}.pkl" for k in ("main", "new")]
        if all(f.exists() for f in fs):
            x, y = (pickle.load(open(f, "rb")) for f in fs); m.update(x["drawn"]); n.update(y["drawn"]); L[:] = [f"{x['path'][-50:]} {y['path'][-50:]} {time.time() - T0:.0f}s"]
        else: L.append(f"missing {s}: " + (tmp_path / f"main{s}.err").read_text()[-300:].replace("\n", " "))
    starts = sorted({k[0] for k in m}); L.append(f"starts {starts}")
    def tab(title, f, keep=lambda *a: True):
        t = defaultdict(lambda: [0, 0, 0, set()]); hs = set()
        for s in starts:
            for v, y, h, d in f(s):
                if keep(s, v, y, h, d):
                    q = t[v]; q[0] += 1; q[1] = min(q[1], d); q[2] = max(q[2], d); q[3].add(y); hs.add((s, h))
        L.append(f"{title}: homes {len(hs)} | " + "; ".join(f"{v[:26]} {q[0]} [{q[1]:.0f},{q[2]:.0f}] {sorted(q[3])[0]}-{sorted(q[3])[-1]}" for v, q in t.items()))
        return hs
    T = lambda s, h: m[s, "homes"][1][h]
    tab("blank main->new entry year", lambda s: gaps(m[s, "blank"], n[s, "blank"]), lambda s, v, y, h, d: y == s)
    tab("blank main->new later", lambda s: gaps(m[s, "blank"], n[s, "blank"]), lambda s, v, y, h, d: y > s)
    tab("no-entry homes, main->new", lambda s: gaps(m[s, "blank"], n[s, "blank"]), lambda s, v, y, h, d: T(s, h) in ("none", "placement"))
    tab("reform main->new", lambda s: gaps(m.get((s, "reform"), {}), n.get((s, "reform"), {})))
    tab("reform main->new not2020 no-entry", lambda s: gaps(m.get((s, "reform"), {}), n.get((s, "reform"), {})), lambda s, v, y, h, d: y != 2020 and T(s, h) in ("none", "placement"))
    a = tab("new blank vs MAIN with nothing entered later, not 2020", lambda s: gaps(m[s, "nothing"], n[s, "blank"]), lambda s, v, y, h, d: y != 2020)
    tab("same, not 2020 nor 2023", lambda s: gaps(m[s, "nothing"], n[s, "blank"]), lambda s, v, y, h, d: y not in (2020, 2023))
    tab("same, 2023 other than COL,totals", lambda s: gaps(m[s, "nothing"], n[s, "blank"]), lambda s, v, y, h, d: y == 2023 and v not in ("cost_of_living_support_payment", "household_benefits", "household_net_income"))
    tab("new blank vs new nothing", lambda s: gaps(n[s, "nothing"], n[s, "blank"]))
    tab("every year entered main->new, not 2020", lambda s: gaps(m[s, "every"], n[s, "every"]), lambda s, v, y, h, d: y != 2020)
    tab("2020 only, nothing: main->new", lambda s: gaps(m[s, "nothing"], n[s, "nothing"]), lambda s, v, y, h, d: y == 2020)
    ch = defaultdict(int)
    for s in starts:
        for v, y, h, d in gaps(m[s, "nothing"], n[s, "blank"]):
            if v == "cost_of_living_support_payment": ch[round(d)] += 1
    L.append(f"COL changes vs main-nothing {dict(ch)}")
    def show(s, h, y):
        q = m[s, "homes"][0]; hh = q["households"][f"h{h}"]; me = " ".join(str({k[:22]: v for k, v in q["people"][p].items() if v not in (0, False)}) for p in hh["members"]).replace("'", "")
        b = [{k[:18]: v for k, v in q["benunits"][x].items() if k != "members"} for x in q["benunits"] if x.startswith(f"b{h}_")]
        dd = {v[:14]: round(float(n[s, 'blank'][v, y][h] - m[s, 'blank'][v, y][h])) for v in {k[0] for k in m[s, 'blank']} if abs(n[s, 'blank'][v, y][h] - m[s, 'blank'][v, y][h]) > .02}
        L.append(f"HOME {s} h{h} y{y} {hh['region']} rent{hh['rent']} {me[:420]} {str(b)[:160]} MOVE {dd}")
    P = [(d, s, h, y) for s in starts for v, y, h, d in gaps(m[s, "blank"], n[s, "blank"]) if v == "household_net_income"]
    L.append(f"net income moves {len(P)} losses {sum(p[0] < 0 for p in P)} gains {sum(p[0] > 0 for p in P)}")
    for p in sorted(P)[:3] + sorted(P)[-3:]: show(*p[1:])
    for p in [p for p in sorted(P) if p[3] == 2020 and p[0] < 0][:3] + [p for p in sorted(P) if p[0] > 0 and p[3] not in (2020, 2023)][-3:]: show(*p[1:])
    pytest.fail(chop(L), pytrace=False)


