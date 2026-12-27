"""Throwaway table: equal people, made-up homes, several trees side by side."""
import json, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

BASE = "6c0385914294ec17b1383a657db6980a1acd464f"
ROOT = Path(__file__).resolve().parents[2]
V = "policyengine_uk/variables/"
CHANGED = ["policyengine_uk/utils/winter_heating.py", V + "gov/dfe/care_to_learn/care_to_learn.py", V + "gov/dfe/childcare_grant/childcare_grant.py", V + "gov/dfe/childcare_grant/childcare_grant_assessed_dependants_income.py", V + "gov/hmrc/capital_gains_tax/adult_index_cg.py", V + "gov/hmrc/income_tax/allowances/makes_marriage_allowance_election.py", V + "household/demographic/is_resolved_household_head.py"]
WORKER = r'''
import json, sys, datetime, random
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
assert policyengine_uk.__file__.startswith(sys.argv[3]), policyengine_uk.__file__
kind, year = sys.argv[1], int(sys.argv[2])
REG = ["NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
def simulate(homes, names):
    sit = {"people": {}, "benunits": {}, "households": {}}; order = []
    for h, (tag, region, fams, listing) in enumerate(homes):
        people = [(f"{f}{n}", p) for f, fam in enumerate(fams) for n, p in fam.items()]
        keys = [k for k, _ in people]; d = dict(people)
        if listing: keys = keys[::-1]
        for k in keys: sit["people"][f"{h}_{k}"] = {a: {year: v} for a, v in d[k].items()}; order.append((h, k))
        for f, fam in enumerate(fams): sit["benunits"][f"{h}_{f}"] = {"members": [f"{h}_{k}" for k in keys if k[0] == str(f)]}
        sit["households"][f"{h}"] = {"members": [f"{h}_{k}" for k in keys], "region": {year: region}}
    sim = Simulation(situation=sit); out = [dict() for _ in homes]
    for n in names:
        if sim.tax_benefit_system.variables[n].entity.key == "person":
            for (h, k), v in zip(order, np.asarray(sim.calculate(n, year)).tolist()): out[h].setdefault(n, {})[k] = round(float(v), 4)
        else:
            for h, v in enumerate(np.asarray(sim.calculate(n, year, map_to="household")).tolist()): out[h][n] = round(float(v), 2)
    return sim, out
def qw_end(y):
    f = datetime.date(y, 9, 1); return datetime.date(y, 9, 15 + (7 - f.weekday()) % 7 + 6)
def num(d): return d.year * 10000 + d.month * 100 + d.day
def age_on_6_october(d): return year - d.year - ((d.month, d.day) > (10, 6))
homes = []
if kind == "winter":
    L = qw_end(year).replace(year=year - 80); one = datetime.timedelta(1)
    dobs = {"May": datetime.date(year - 80, 5, 1), "week": L, "after": L + one, "Oct6": datetime.date(year - 80, 10, 6), "Oct7": datetime.date(year - 80, 10, 7), "73": datetime.date(year - 73, 5, 1), "73b": datetime.date(year - 73, 6, 1)}
    for r in REG:
        for x in dobs:
            for y in dobs:
                for rep in ("a", "b", "ab"):
                    for third in (None, 25000, 50000):
                        for head in (None, "b"):
                            fam = {n: {"age": age_on_6_october(dobs[k]), "date_of_birth": num(dobs[k]), "pension_credit_reported": 500 if n in rep else 0, "is_claimant_or_partner": True, "private_pension_income": 0, **({} if head is None else {"is_benunit_head": n == head})} for n, k in (("a", x), ("b", y))}
                            fams = [fam]
                            if third: fams.append({"c": {"age": 80, "date_of_birth": num(dobs["May"]), "pension_credit_reported": 0, "is_claimant_or_partner": True, "private_pension_income": third, **({} if head is None else {"is_benunit_head": True})}})
                            homes.append(([r, x, y, rep, third, head], r, fams, 0))
    names = ["winter_fuel_payment", "pension_age_winter_heating_payment", "winter_fuel_payment_charge", "household_net_income", "pension_credit"]
elif kind == "limit":
    for r in REG:
        for back in range(60, 68):
            for m in range(1, 13):
                d = datetime.date(year - back, m, 6 if m % 2 else 21)
                for other in (73, 80, back):
                    e = datetime.date(year - other, 5, 1)
                    for rep in ("a", "ab"):
                        homes.append(([r, back, m, other, rep], r, [{n: {"age": age_on_6_october(q), "date_of_birth": num(q), "pension_credit_reported": 500 if n in rep else 0, "is_claimant_or_partner": True, "gender": "FEMALE" if n == "a" else "MALE"} for n, q in (("a", d), ("b", e))}], 0))
    names = ["winter_fuel_payment", "pension_age_winter_heating_payment", "household_net_income"]
elif kind == "gains":
    rng = random.Random(3384)
    for i in range(300):
        n = rng.choice([2, 3, 3, 3, 4, 5]); g = rng.choice([5000, 10000, 60000]); heads = rng.choice([0, 1, 2]); same = rng.random() < .5; base = rng.randrange(20, 60)
        ps = [{"age": base if same else rng.randrange(20, 65), "capital_gains_before_response": g, "employment_income": rng.choice([0, 0, 20000, 70000]), "is_claimant_or_partner": True} for _ in range(n)]
        fams = [{"a": ps[0], "b": ps[1]}] + [{"c": p} for p in ps[2:]]
        if heads == 1:
            for f in fams:
                for j, p in enumerate(f.values()): p["is_benunit_head"] = j == len(f) - 1
        if heads == 2:
            w = rng.randrange(n)
            for j, p in enumerate(ps): p["is_household_head"] = j == w
        r = rng.choice(REG[:2] + REG[3:])
        for o in (0, 1): homes.append(([g, n, [p["employment_income"] for p in ps]], r, fams, o))
    names = ["adult_index_cg", "marginal_tax_rate_on_capital_gains", "capital_gains_tax", "household_net_income"]
elif kind == "families":
    for head in ("a", "b", None):
        for o in (0, 1):
            for r in ("NORTH_WEST", "LONDON"):
                for cb in ("a", "b", None):
                    par = {n: {"age": 18, "current_education": "UPPER_SECONDARY", "is_parent": True, "is_claimant_or_partner": True, "child_benefit_reported": 1400 if n == cb else 0, **({} if head is None else {"is_benunit_head": n == head})} for n in "ab"}
                    par["k"] = {"age": 1, "is_claimant_or_partner": False, "childcare_expenses": 5200, **({} if head is None else {"is_benunit_head": False})}
                    homes.append((["care", head, o, r, cb], r, [par], o))
                for claim in ("a", "b", "ab"):
                    par = {n: {"age": 30, "current_education": "TERTIARY", "childcare_grant_full_time_student": True, "is_parent": True, "is_claimant_or_partner": True, "would_claim_childcare_grant": n in claim, **({} if head is None else {"is_benunit_head": n == head})} for n in "ab"}
                    par["k"] = {"age": 4, "is_claimant_or_partner": False, "childcare_expenses": 5200, **({} if head is None else {"is_benunit_head": False})}
                    homes.append((["grant", head, o, r, claim], r, [par], o))
            for r in REG:
                sp = {n: {"age": 73, "is_claimant_or_partner": True, "private_pension_income": 8000, "dividend_income": 12000, **({} if head is None else {"is_benunit_head": n == head})} for n in "ab"}
                homes.append((["marriage", head, o, r, None], r, [sp], o))
    names = ["care_to_learn", "childcare_grant", "income_tax", "household_net_income", "universal_credit"]
elif kind == "elections":
    for elect in "ab":
        for o in (0, 1):
            for r in REG:
                sp = {n: {"age": 73, "is_claimant_or_partner": True, "private_pension_income": 8000, "dividend_income": 12000, "is_benunit_head": n == "b", "makes_marriage_allowance_election": n == elect} for n in "ab"}
                homes.append((["elect", elect, o, r], r, [sp], o))
    names = ["income_tax", "household_net_income"]
sim, out = simulate(homes, names)
extra = {}
if kind == "winter":
    p = sim.tax_benefit_system.parameters(f"{year}-10-01").gov
    for s, node in (("W", p.dwp.winter_fuel_payment.amount), ("S", p.social_security_scotland.pawhp.amount)):
        extra[s] = [float(node[k]) for k in ("lower", "higher", "lower_shared", "higher_shared_with_under_80", "higher_shared_with_80_or_over")]
json.dump({"homes": [h[0] for h in homes], "orders": [h[3] for h in homes], "out": out, "extra": extra}, open(sys.argv[4], "w"))
'''


def trees():
    tmp = Path(tempfile.mkdtemp())
    main = tmp / "main"
    subprocess.run(["git", "fetch", "--depth", "1", "origin", BASE], cwd=ROOT, check=True)
    subprocess.run(["git", "worktree", "add", "--detach", str(main), BASE], cwd=ROOT, check=True)
    found = {"main": main, "now": ROOT}
    for name in ("without", "small"):
        shutil.copytree(ROOT / "policyengine_uk", tmp / name / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
        found[name] = tmp / name
    for path in CHANGED:
        shutil.copy(main / path, found["without"] / path)
    shutil.copy(main / CHANGED[4], found["small"] / CHANGED[4])
    shutil.copy(main / CHANGED[1], found["small"] / CHANGED[1])
    shutil.copy(ROOT / "policyengine_uk/tests/zz_small/winter_heating.txt", found["small"] / CHANGED[0])
    return tmp, found


def show(tag, r, names):
    return tag + " " + "  ".join(f"{t}: " + ",".join(str(r[t]["out"][tag_i][n]) if not isinstance(r[t]["out"][tag_i][n], dict) else "/".join(f"{v:g}" for _, v in sorted(r[t]["out"][tag_i][n].items())) for tag_i, n in names) for t in ("main", "now", "small"))


def test_table():
    tmp, found = trees()
    (tmp / "w.py").write_text(WORKER)
    jobs = [(k, y, t) for y in range(2015, 2031) for k in ("winter", "limit") for t in found]
    jobs += [(k, y, t) for y in (2026, 2027) for k in ("gains", "families", "elections") for t in found]

    def work(job):
        k, y, t = job
        o = tmp / f"{k}{y}{t}.json"
        r = subprocess.run([sys.executable, str(tmp / "w.py"), k, str(y), str(found[t]), str(o)], cwd=tmp, env={**os.environ, "PYTHONPATH": str(found[t]), "OMP_NUM_THREADS": "1"}, capture_output=True, text=True)
        assert r.returncode == 0, (job, r.stderr[-1500:])
        return json.loads(o.read_text())

    with ThreadPoolExecutor(4) as pool:
        got = dict(zip(jobs, pool.map(work, jobs)))
    T = []
    # Winter payments against the hand rule for each possible payee.
    W, P = "winter_fuel_payment", "pension_age_winter_heating_payment"
    hand = {"W": [200, 300, 100, 200, 150], 2025: [203.40, 305.10, 101.70, 203.40, 152.55], 2026: [211.15, 316.70, 105.55, 211.15, 158.35], 2024: [200, 300]}
    total = {}
    for y in range(2015, 2031):
        r = {t: got["winter", y, t] for t in found}
        n = dict.fromkeys(("homes", "sole wrong main", "sole wrong now", "main impossible", "now impossible", "small impossible", "swap", "third moves", "net moves", "small third", "small net", "without moves", "charge moves"), 0)
        size = set(); worst = 0
        for i, (reg, x, z, rep, third, head) in enumerate(r["main"]["homes"]):
            scot = reg == "SCOTLAND" and y >= 2024
            a = hand.get(y) if scot and y <= 2026 else r["now"]["extra"]["S"] if scot else hand["W"]
            in_time = {"0a": x in ("May", "week"), "0b": z in ("May", "week")}

            def law(payee):
                w = {"0a": 0, "0b": 0}
                w[payee] = a[1] if any(in_time.values()) else a[0]
                if third:
                    w["1c"] = 0 if y == 2024 else a[4] if in_time[payee] else a[3]
                return w

            val = {t: {k: r[t]["out"][i][W][k] + r[t]["out"][i][P][k] for k in r[t]["out"][i][W]} for t in found}
            same = lambda u, v: all(abs(u[k] - v[k]) < 0.006 for k in v)
            n["homes"] += 1
            if len(rep) == 1:
                n["sole wrong main"] += not same(val["main"], law("0" + rep)); n["sole wrong now"] += not same(val["now"], law("0" + rep))
            else:
                for t in ("main", "now", "small"):
                    n[t + " impossible"] += not (same(val[t], law("0a")) or same(val[t], law("0b")))
            net = {t: r[t]["out"][i]["household_net_income"] for t in found}
            n["swap"] += not same(val["main"], val["now"]); n["without moves"] += not same(val["main"], val["without"])
            if third:
                d = val["now"]["1c"] - val["main"]["1c"]
                if abs(d) > 0.006: n["third moves"] += 1; size.add(round(d, 2))
                n["small third"] += abs(val["small"]["1c"] - val["main"]["1c"]) > 0.006
                ch = "winter_fuel_payment_charge"; n["charge moves"] += abs(r["now"]["out"][i][ch]["1c"] - r["main"]["out"][i][ch]["1c"]) > 0.006
            d = net["now"] - net["without"]; n["net moves"] += abs(d) > 0.02; worst = min(worst, d); n["small net"] += abs(net["small"] - net["without"]) > 0.02
        T.append(f"winter {y}: " + ", ".join(f"{k} {v}" for k, v in n.items()) + f"; third by {sorted(size)}; net at most {worst:.2f}")
    for y in range(2015, 2031):
        r = {t: got["limit", y, t] for t in found}; c = {}
        for i, tag in enumerate(r["main"]["homes"]):
            o = {t: (r[t]["out"][i][W], r[t]["out"][i][P]) for t in found}
            if o["main"] != o["now"]: c["move", tag[3] == tag[1]] = c.get(("move", tag[3] == tag[1]), 0) + 1
            if abs(r["now"]["out"][i]["household_net_income"] - r["without"]["out"][i]["household_net_income"]) > 0.02: c["net"] = c.get("net", 0) + 1
            if any(o["now"][0].values()) or any(o["now"][1].values()): c["paid"] = c.get("paid", 0) + 1
        T.append(f"limit {y}: {len(r['main']['homes'])} homes {c}")
    r = {t: got["winter", 2026, t] for t in found}
    for i, tag in enumerate(r["main"]["homes"]):
        if tag[1:] in (["after", "week", "ab", 25000, None], ["after", "week", "a", 25000, None], ["after", "week", "b", 25000, None], ["after", "week", "ab", 50000, None], ["73", "73", "ab", None, "b"], ["after", "week", "ab", None, None]) and tag[0] in ("WALES", "SCOTLAND"):
            T.append(show(str(tag), r, [(i, W if tag[0] == "WALES" else P), (i, "winter_fuel_payment_charge"), (i, "household_net_income")]))
    for y in (2026, 2027):
        r = {t: got["gains", y, t] for t in found}; c = {}
        for i, (g, k, inc) in enumerate(r["main"]["homes"]):
            keys = sorted(r["main"]["out"][i]["adult_index_cg"]); rates = {}
            names = ["0a", "0b"] + ["%dc" % (j + 1) for j in range(k - 2)]
            for m, e in zip(names, inc):
                free = max(37_700 - max(e - 12_570, 0), 0); tax = lambda q: 0.18 * min(q, free) + 0.24 * max(q - free, 0)
                rates[m] = (tax(g + 1000 - 3000) - tax(g - 3000)) / 1000
            w = {t: {m: abs(r[t]["out"][i]["marginal_tax_rate_on_capital_gains"][m] - rates[m]) < 0.001 for m in names} for t in found}
            for t in ("now", "without", "small"):
                for m in names:
                    e = "nearer" if w[t][m] > w["main"][m] else "further" if w[t][m] < w["main"][m] else "same"; c[t, k > 2, e] = c.get((t, k > 2, e), 0) + 1
                c[t, "tax"] = c.get((t, "tax"), 0) + (r[t]["out"][i]["capital_gains_tax"] != r["main"]["out"][i]["capital_gains_tax"]); c[t, "net"] = c.get((t, "net"), 0) + (abs(r[t]["out"][i]["household_net_income"] - r["without"]["out"][i]["household_net_income"]) > 0.02)
        T.append(f"gains {y}: " + ", ".join(f"{'/'.join(map(str, k))} {v}" for k, v in sorted(c.items(), key=str)))
        r = {t: got["families", y, t] for t in found}; c = {}
        for i, tag in enumerate(r["main"]["homes"]):
            v = {"care": "care_to_learn", "grant": "childcare_grant", "marriage": "income_tax"}[tag[0]]
            m = {t: r[t]["out"][i][v] for t in found}
            k = tag[0]; moved = any(abs(m["now"][q] - m["main"][q]) > 0.006 for q in m["now"])
            c[k, "homes"] = c.get((k, "homes"), 0) + 1; c[k, "person moves"] = c.get((k, "person moves"), 0) + moved
            c[k, "small moves"] = c.get((k, "small moves"), 0) + any(abs(m["small"][q] - m["main"][q]) > 0.006 for q in m["now"])
            c[k, "family total moves"] = c.get((k, "family total moves"), 0) + (abs(sum(m["now"].values()) - sum(m["main"].values())) > 0.011)
            c[k, "net or UC moves"] = c.get((k, "net or UC moves"), 0) + any(abs(r["now"]["out"][i][q] - r["without"]["out"][i][q]) > 0.02 for q in ("household_net_income", "universal_credit"))
            if y == 2026 and (moved or tag[4] in ("a", "b")) and tag[3] in ("NORTH_WEST", "WALES") and tag[2] == 0 and tag[1] == "b":
                T.append(show(str(tag), r, [(i, v), (i, "household_net_income")]))
        T.append(f"families {y}: {c}")
        r = {t: got["elections", y, t] for t in found}
        T += [show(str(tag), r, [(i, "income_tax"), (i, "household_net_income")]) for i, tag in enumerate(r["main"]["homes"]) if y == 2026 and tag[2] == 0 and tag[3] == "WALES"]
    pytest.fail("\n".join(T), pytrace=False)
