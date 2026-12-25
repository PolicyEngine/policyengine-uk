import random
from datetime import date
import numpy as np, pytest
from policyengine_uk import Simulation

def sit(p, fams=None, country=None, year=2025):
    fams = fams or [list(p)]
    h = {"members": list(p)}
    if country: h["country"] = {year: country}
    return {"people": p, "benunits": {f"b{i}": {"members": f} for i, f in enumerate(fams)}, "households": {"h": h}}

def run(s, v, y):
    try:
        return "%.2f" % float(Simulation(situation=s).calculate(v, y).sum())
    except ValueError as e:
        m = str(e)
        return "STOP" if "on 6 October" in m else "ERR " + m[:60]
    except Exception as e:
        return type(e).__name__ + " " + str(e)[:60]

def test_years():
    out = []
    for y in (2015, 2018, 2020, 2024, 2025, 2026, 2030):
        for age, off in ((70, 1), (70, -1), (40, 1), (40, 11), (5, 1), (15, 1), (66, -1), (0, -3)):
            b = date(y - age + off, 7, 1)
            p = {"a": {"age": {y: age}, "date_of_birth": {y: int(b.strftime("%Y%m%d"))}, "aa_category": {y: "HIGHER"}}}
            out.append(f"{y} {age} {off:+d} AA={run(sit(p,year=y),'attendance_allowance',y)} HNI={run(sit(p,year=y),'household_net_income',y)}")
    from collections import Counter
    c = Counter(" ".join(l.split()[3:]) if "STOP" in l else l for l in out)
    pytest.fail("YEARS\n" + "\n".join(f"{n} x {k}" for k, n in c.items()))

def test_drawn():
    r = random.Random(5); rows = {"mismatch": {}, "fit_same": 0, "fit_diff": []}
    for i in range(45):
        y = r.choice([2015, 2018, 2021, 2024, 2025, 2026, 2028]); n = r.choice([1, 2, 3])
        names = [f"p{k}" for k in range(n)]
        ages = [r.choice([1, 9, 17, 24, 45, 63, 65, 66, 67, 71, 88]) if k else r.choice([24, 45, 65, 66, 67, 71, 88]) for k in range(n)]
        c = r.choice(["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
        base = {m: {"age": {y: a}, "aa_category": {y: r.choice(["HIGHER", "LOWER", "NONE"])}} for m, a in zip(names, ages)}
        fams = [names] if r.random() < .6 or n == 1 else [names[:1], names[1:]]
        if n > 1 and len(fams) == 2: base[fams[1][0]]["age"] = {y: 45}
        def dob(a, m, d): return (y - a - (1 if (m, d) > (10, 6) else 0)) * 10000 + m * 100 + d
        fit = {k: {**v, "date_of_birth": {y: dob(v["age"][y], r.randint(1, 12), r.randint(1, 28))}} for k, v in base.items()}
        bad = {k: dict(v) for k, v in fit.items()}; w = r.choice(names)
        bad[w]["date_of_birth"] = {y: bad[w]["date_of_birth"][y] + 10000 * r.choice([-1, 1, 5])}
        for v in ("attendance_allowance", "household_net_income"):
            a, f, b = (run(sit(q, fams, c, y), v, y) for q in (base, fit, bad))
            key = (v, "STOP" if b == "STOP" else "amount/other " + ("ERR" if "E" in b else ""))
            rows["mismatch"][key] = rows["mismatch"].get(key, 0) + 1
            if a == f: rows["fit_same"] += 1
            else: rows["fit_diff"].append((v, y, [x["age"][y] for x in fit.values()], [x["date_of_birth"][y] for x in fit.values()], a, f))
    pytest.fail("DRAWN %s same=%d diff=%d\n" % (rows["mismatch"], rows["fit_same"], len(rows["fit_diff"])) + "\n".join(map(str, rows["fit_diff"][:25])))

def test_scan():
    y = 2025
    p = {"a": {"age": {y: 70}, "date_of_birth": {y: 19551007}}}
    s = Simulation(situation=sit(p)); stop = []
    names = sorted(s.tax_benefit_system.variables)
    for v in names:
        try: s.calculate(v, y)
        except ValueError as e:
            if "on 6 October" in str(e): stop.append(v)
        except Exception: pass
    pytest.fail(f"SCAN {len(stop)} of {len(names)} stop\n" + "\n".join(" ".join(stop[i:i+8]) for i in range(0, len(stop), 8)))
