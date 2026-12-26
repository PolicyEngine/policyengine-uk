"""Throwaway comparison of two trees. Not for merging."""
import os, pickle, subprocess, sys, pathlib
from collections import defaultdict
import numpy as np
import pytest
HERE = pathlib.Path(__file__).parent; ROOT = HERE.parent.parent
MAIN = "3e1d734e204a40e327b9eda004c1a53c8058f0fa"


@pytest.fixture(scope="module", params=["one", "two"])
def pair(request, tmp_path_factory):
    seed = request.param; t = tmp_path_factory.mktemp(seed); m = t / "main"
    subprocess.run(["git", "fetch", "--quiet", "--depth", "1", "origin", MAIN], cwd=ROOT, check=False)
    m.mkdir(); subprocess.run(f"git -C {ROOT} archive {MAIN} policyengine_uk | tar -x -C {m}", shell=True, check=True)
    ps = []
    for name, tree in (("main", m), ("new", ROOT)):
        ps.append(subprocess.Popen([sys.executable, str(HERE / "zz_reader_driver.py"), str(t / f"{name}.pkl"), seed, "90", "4"], cwd=t, env={**os.environ, "PYTHONPATH": str(tree)}, stdout=subprocess.DEVNULL, stderr=open(t / f"{name}.err", "w")))
    for p in ps: p.wait()
    r = []
    for name in ("main", "new"):
        f = t / f"{name}.pkl"
        if not f.exists(): pytest.fail((t / f"{name}.err").read_text()[-1500:], pytrace=False)
        r.append(pickle.load(open(f, "rb")))
    return seed, *r


def chop(lines): return "\n".join(x[i:i + 390] for x in lines for i in range(0, len(x), 390))


def gaps(a, b):
    for k in a:
        d = b[k] - a[k]
        for h in np.flatnonzero(np.abs(d) > 0.02): yield k[0], k[1], int(h), float(d[h])


def test_drawn(pair):
    seed, M, N = pair; L = [f"SEED {seed} {M['path'][-60:]} {N['path'][-60:]}"]; m, n = M["drawn"], N["drawn"]
    starts = sorted({k[0] for k in m})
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
    tab("reform main->new", lambda s: gaps(m[s, "reform"], n[s, "reform"]))
    tab("reform main->new not2020 no-entry", lambda s: gaps(m[s, "reform"], n[s, "reform"]), lambda s, v, y, h, d: y != 2020 and T(s, h) in ("none", "placement"))
    a = tab("new blank vs MAIN with nothing entered later, not 2020", lambda s: gaps(m[s, "nothing"], n[s, "blank"]), lambda s, v, y, h, d: y != 2020)
    tab("same, not 2020 nor 2023", lambda s: gaps(m[s, "nothing"], n[s, "blank"]), lambda s, v, y, h, d: y not in (2020, 2023))
    tab("same, 2023 other than COL,totals", lambda s: gaps(m[s, "nothing"], n[s, "blank"]), lambda s, v, y, h, d: y == 2023 and v not in ("cost_of_living_support_payment", "household_benefits", "household_net_income", "gov_balance"))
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


def test_fixed(pair):
    seed, M, N = pair
    if seed != "one": pytest.skip()
    L = []
    for k in M["fixed"]:
        a, b = str(M["fixed"][k]), str(N["fixed"][k])
        L.append(f"[{k}] SAME {a}" if a == b else f"[{k}] MAIN {a} NEW {b}")
    pytest.fail(chop([x.replace("universal_credit", "uc").replace("household_net_income", "net").replace("cost_of_living_means_tested_payment", "col").replace("extended_childcare_entitlement", "ece").replace("lifetime_isa_withdrawal_charge", "chg").replace("uc_is_in_startup_period", "SU") for x in L]), pytrace=False)
