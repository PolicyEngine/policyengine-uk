"""Processor time of main and of this branch, in turns on one machine. Fails on purpose so that the table is printed."""
import json, os, subprocess, sys, time
from pathlib import Path
from statistics import median

MAIN = "1298198311ebbaf78f48b8e515448bc439f4bbe2"
WORKER = r'''
import json, random, sys, time
import policyengine_uk
from policyengine_uk import Simulation
def homes(n, Y, regions, count):
    r = random.Random(3362); P, B, H = {}, {}, {}
    for i in range(n):
        m = []
        def add(**f):
            k = f"p{i}_{len(m)}"; m.append(k); P[k] = {a: {Y: b} for a, b in f.items()}
        add(age=r.randint(25, 60), employment_income=r.choice([0, 0, 9000, 15000, 27000]) if n > 1 else 9000)
        couple = r.random() < 0.5
        if couple: add(age=r.randint(25, 60), employment_income=r.choice([0, 12000, 30000]))
        for _ in range(r.choice([0, 0, 1, 2, 3]) if n > 1 else 1): add(age=r.choice([1, 3, 5, 8, 11, 14]))
        B[f"b{i}"] = {"members": m, "is_married": {Y: couple}}
        H[f"h{i}"] = {"members": m, "region": {Y: r.choice(regions)}, "rent": {Y: 7000}, "tenure_type": {Y: "RENT_FROM_COUNCIL"}}
    s = dict(people=P, benunits=B, households=H)
    if count > 1: s["axes"] = [[dict(name="savings_interest_income", min=0, max=900, count=count, period=Y)]]
    return s
UK = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"]
CASES = {"NI family, 2017": (homes(1, 2017, UK[3:4], 1), 2017), "London family, 2017": (homes(1, 2017, UK[:1], 1), 2017), "NI family, 2026": (homes(1, 2026, UK[3:4], 1), 2026), "20,000 homes, 2017": (homes(400, 2017, UK, 50), 2017), "20,000 homes, 2026": (homes(400, 2026, UK, 50), 2026)}
print(json.dumps(policyengine_uk.__file__), flush=True)
for line in sys.stdin:
    s, Y = CASES[line.strip()]
    sim = Simulation(situation=json.loads(json.dumps(s), object_hook=lambda d: {int(k) if k.isdigit() else k: v for k, v in d.items()}))
    c, w = time.process_time(), time.perf_counter()
    v = sim.calculate("household_net_income", Y)
    c, w = time.process_time() - c, time.perf_counter() - w
    print(json.dumps([c, w, float(v.sum()), len(v)]), flush=True)
'''


def test_time(tmp_path):
    here = Path(__file__).parents[2]
    tree = tmp_path / "main"
    subprocess.run(["git", "init", "-q", str(tree)], check=True)
    subprocess.run(["git", "-C", str(tree), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk", MAIN], check=True)
    subprocess.run(["git", "-C", str(tree), "checkout", "-q", "FETCH_HEAD"], check=True)
    script = tmp_path / "worker.py"
    script.write_text(WORKER)
    one = {k: "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")}
    start = time.time()
    run = {}
    for name, path in (("main", tree), ("here", here)):
        run[name] = subprocess.Popen([sys.executable, str(script)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=tmp_path, env={**os.environ, **one, "PYTHONPATH": str(path)})
        assert json.loads(run[name].stdout.readline()).startswith(str(path) + "/"), name

    def ask(name, case):
        run[name].stdin.write(case + "\n")
        run[name].stdin.flush()
        return json.loads(run[name].stdout.readline())

    cases = ["NI family, 2017", "London family, 2017", "NI family, 2026", "20,000 homes, 2017", "20,000 homes, 2026"]
    out = {(n, c): [] for n in run for c in cases}
    for n in run:
        ask(n, cases[0])
    i = 0
    while i < 15 and time.time() - start < 840:
        for c in cases:
            for n in ("main", "here") if i % 2 else ("here", "main"):
                out[n, c].append(ask(n, c))
        i += 1
    text = [f"ROUNDS {i}"]
    for c in cases:
        a, b = ([x[0] for x in out[n, c]] for n in ("main", "here"))
        p = sorted(y / x - 1 for x, y in zip(a, b))
        text.append(f"{c}: processor seconds main {median(a):.3f} ({min(a):.3f}-{max(a):.3f}), here {median(b):.3f} ({min(b):.3f}-{max(b):.3f}), medians {median(b) / median(a) - 1:+.1%}, median of pairs {median(p):+.1%}, pairs {p[0]:+.1%} to {p[-1]:+.1%}, fastest {min(b) / min(a) - 1:+.1%}; homes {out['main', c][0][3]}, sums {out['main', c][0][2]:.2f} / {out['here', c][0][2]:.2f}")
    for n in run:
        run[n].stdin.close()
    raise AssertionError("\n".join(text))
