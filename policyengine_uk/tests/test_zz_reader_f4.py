import random, time
from collections import defaultdict
import numpy as np
import pytest
import policyengine_uk.simulation as S
from policyengine_uk import Simulation

REAL = getattr(S, "complete_group_members", None)
REGIONS = ["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "SOUTH_WEST"]
BVARS = ["universal_credit", "child_benefit", "pension_credit", "housing_benefit", "child_tax_credit", "esa_income", "jsa_income", "income_support"]


def num(r, v):
    return r.choice([int, int, float, np.int64, np.float32, np.float64])(v)


def edu(age, uni=False):
    if uni:
        return "TERTIARY"
    return "UPPER_SECONDARY" if 16 <= age < 20 else "PRIMARY" if 5 <= age < 16 else "NOT_IN_EDUCATION"


def draw(r, kind, year):
    """ages, true families, homes, earnings, students"""
    A = lambda lo=20, hi=64: r.randint(lo, hi)
    pay = lambda: r.choice([0, 0, 6000, 12000, 20000, 30000, 60000, -3000])
    kids = [r.randint(0, 19) for _ in range(r.randint(1, 4))]
    p = A(38, 60)
    q = max(20, p + r.randint(-8, 8))
    ages, fam, uni = [], None, set()
    homes = None
    if kind == "lone":
        ages = [A(16, 80)]
    elif kind == "couple":
        x = A(20, 80); ages = [x, max(18, x + r.randint(-9, 9))]
    elif kind == "lone parent+kids":
        ages = [A(20, 55)]; ages += [min(k, max(0, ages[0] - 17)) for k in kids]
    elif kind == "couple+kids":
        x = A(20, 55); ages = [x, max(18, x + r.randint(-5, 5))]; ages += [min(k, max(0, min(ages) - 17)) for k in kids]
    elif kind.startswith("couple+grown"):
        g = r.randint(20, min(30, min(p, q) - 17)) if min(p, q) - 17 >= 20 else 20
        ages = [p, q, g]; fam = [0, 0, 1]
        if "student" in kind: ages[2] = g = min(g, 22); uni = {2}
        if "+kids" in kind: ages += kids[:3]; fam += [0] * len(kids[:3])
    elif kind == "lone parent+2 grown":
        ages = [p + 6, 20 + r.randint(0, 5), 20 + r.randint(0, 5)]; fam = [0, 1, 2]
    elif kind == "flatmates":
        ages = [A(20, 40) for _ in range(r.randint(3, 6))]; fam = list(range(len(ages)))
    elif kind == "homes: single|single":
        ages = [A(), A()]; fam = [0, 1]; homes = [0, 1]
    elif kind == "homes: parent+kids|ex":
        ages = [p, *kids, q]; ages[1:-1] = [min(k, p - 17) for k in kids]; fam = [0] * (1 + len(kids)) + [1]; homes = fam
    elif kind == "homes: couple|single":
        ages = [p, q, A()]; fam = [0, 0, 1]; homes = fam
    elif kind == "homes: couple+kids|single":
        ages = [p, q, *kids[:3], A()]; fam = [0] * (len(ages) - 1) + [1]; homes = fam
    elif kind == "homes: couple|couple":
        x = A(25, 60); ages = [p, q, x, x + 2]; fam = [0, 0, 1, 1]; homes = fam
    elif kind == "homes: two singles|single":
        ages = [A(), A(), A()]; fam = [0, 1, 2]; homes = [0, 0, 1]
    elif kind == "homes: couple+grown|single":
        ages = [p, q, max(20, min(p, q) - r.randint(18, 30)), A()]; fam = [0, 0, 1, 2]; homes = [0, 0, 0, 1]
    fam = fam or [0] * len(ages)
    n = len(ages)
    homes = homes or [0] * n
    earn = [0 if (a < 16 or a >= 67 or a < 20 and i > 1) else pay() for i, a in enumerate(ages)]
    if "earning" in kind: earn[2] = r.choice([15000, 22000, 30000])
    if "idle" in kind or "student" in kind: earn[2] = 0
    return ages, fam, homes, earn, uni


ONE = ["lone", "couple", "lone parent+kids", "couple+kids"]
GROWN = ["couple+grown student", "couple+grown earning", "couple+grown idle", "couple+grown earning+kids"]
OTHER = ["homes: two singles|single", "homes: couple+grown|single", "lone parent+2 grown", "flatmates", "homes: single|single", "homes: parent+kids|ex", "homes: couple|single", "homes: couple+kids|single", "homes: couple|couple"]


def case(r, kind, year):
    ages, fam, homes, earn, uni = draw(r, kind, year)
    people = {}
    for i, a in enumerate(ages):
        age = {year: num(r, a)}
        if r.random() < 0.3: age[year + 1] = num(r, a + 1)
        people[f"p{i}"] = {"age": age, "employment_income": {year: max(0, earn[i])}, "self_employment_income": {year: min(0, earn[i])}, "current_education": {year: edu(a, i in uni)}}
    hh = {}
    region = r.choice(REGIONS)
    for h in sorted(set(homes)):
        hh[f"h{h}"] = {"members": [f"p{i}" for i in range(len(ages)) if homes[i] == h], "region": {year: region}, "tenure_type": {year: "RENT_FROM_COUNCIL"}, "rent": {year: r.choice([0, 5200])}, "council_tax": {year: r.choice([0, 1200])}}
    if len(hh) == 1 and r.random() < 0.5:
        hh["h0"]["members"] = []
    return people, hh, fam, homes


def units_of(people, hh, how, fam):
    names = list(people)
    if how == "listed":
        return [[names[i] for i in range(len(names)) if fam[i] == f] for f in sorted(set(fam))]
    if how == "main" or REAL is None:
        return [names]
    if how == "fix":
        lists = [h["members"] for h in hh.values()]
        grown = lambda n: all(a >= 20 for a in people[n]["age"].values())
        if sum(map(len, lists)) == len(names) and all(any(map(grown, m)) for m in lists):
            return lists
        return [names]
    out = REAL({"people": people, "households": hh, "benunits": {"f": {}}})["benunits"]
    return [u["members"] for u in out.values()] if len(out) > 1 else [names]


@pytest.mark.parametrize("years", [range(2015, 2019), range(2019, 2023), range(2023, 2027), range(2027, 2031)])
def test_a_drawn(years):
    stat = defaultdict(lambda: defaultdict(float)); worst = {}
    fails = []
    for year in years:
        r = random.Random(77000 + year)
        kinds = [ONE[i % 4] for i in range(200)] + [GROWN[i % 4] for i in range(56)] + [OTHER[i % 9] for i in range(108)]
        cases = [(k, *case(r, k, year)) for k in kinds]
        res = {}
        for how in ("listed", "main", "branch", "fix"):
            sit = {"people": {}, "benunits": {}, "households": {}}
            bu_case, hh_case = [], []
            for c, (k, people, hh, fam, homes) in enumerate(cases):
                pre = f"c{c}_"
                sit["people"].update({pre + n: v for n, v in people.items()})
                for j, u in enumerate(units_of(people, hh, how, fam)):
                    sit["benunits"][f"{pre}u{j}"] = {"members": [pre + n for n in u]}; bu_case.append(c)
                for h, v in hh.items():
                    sit["households"][pre + h] = {**v, "members": [pre + n for n in (v["members"] or people)]}; hh_case.append(c)
            sim = Simulation(situation=sit)
            net = sim.calculate("household_net_income", year).astype(float)
            ben = sum(sim.calculate(v, year).astype(float) for v in BVARS)
            res[how] = (net, np.bincount(bu_case, ben, len(cases)), np.array(hh_case), len(bu_case))
        hc = res["listed"][2]
        for c, (k, people, hh, fam, homes) in enumerate(cases):
            s = stat[k]; s["n"] += 1
            split = len(units_of(people, hh, "branch", fam)) > 1; s["split"] += split
            i = hc == c
            T, M, Bc, Fx = (res[h][0][i] for h in ("listed", "main", "branch", "fix"))
            em = np.abs(M - T); ef = np.abs(Fx - T); s["FIX right"] += (ef < 0.02).all(); s["FIX further"] += (ef > em + 0.02).any(); s["FIX nearer"] += (ef < em - 0.02).any()
            em, eb = np.abs(M - T), np.abs(Bc - T)
            s["main right"] += (em < 0.02).all(); s["branch right"] += (eb < 0.02).all()
            s["further"] += (eb > em + 0.02).any(); s["nearer"] += (eb < em - 0.02).any()
            s["was right, now wrong"] += ((em < 0.02).all() and (eb > 0.02).any())
            g = (eb - em).max()
            if g > worst.get(k, (0.02,))[0]:
                worst[k] = (g, year, [int(x["age"][year]) for x in people.values()], [x["employment_income"][year] + x["self_employment_income"][year] for x in people.values()], T.round(2).tolist(), M.round(2).tolist(), Bc.round(2).tolist())
    out = [f"YEARS {years}"]
    one = defaultdict(float)
    for k in ONE:
        for a, b in stat.pop(k).items(): one[a] += b
    stat["ALL ONE-FAMILY KINDS"] = one
    for k, s in stat.items():
        out.append(f"{k}: " + ", ".join(f"{a}={int(b)}" for a, b in s.items() if b or a == "FIX further"))
        if k in worst: out.append("   worst %.2f %s ages %s earn %s listed %s main %s branch %s" % worst[k])
    pytest.fail("\n".join(out))


def run(sit, y=2025, main=False, bvars=("universal_credit",)):
    old = REAL
    if REAL and main: S.complete_group_members = lambda s: s
    try:
        sim = Simulation(situation=sit)
        return [sim.populations["benunit"].nb_persons().tolist(), sim.populations["household"].nb_persons().tolist(), sim.calculate("universal_credit", y).round(2).tolist(), sim.calculate("household_net_income", y).round(2).tolist()]
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:90]}"
    finally:
        if REAL: S.complete_group_members = old


def P(age, pay=0, uni=False, **kw):
    d = {"age": {2025: age}, "employment_income": {2025: pay}}
    if uni: d["current_education"] = {2025: "TERTIARY"}
    return {**d, **kw}


def H(*m, rent=0, ct=0):
    return {"members": list(m), "region": {2025: "NORTH_EAST"}, "tenure_type": {2025: "RENT_FROM_COUNCIL"}, "rent": {2025: rent}, "council_tax": {2025: ct}}


HARD = {
    "couple 1 earner 30k+son 20 earning 20k": ([P(45, 30000), P(46), P(20, 20000)], None, {}, [[0, 1], [2]]),
    "couple 0+daughter 20 student": ([P(45), P(46), P(20, 0, True)], None, {}, [[0, 1], [2]]),
    "same is_couple": ([P(45), P(46), P(20, 0, True)], None, {"is_couple": {2025: True}}, [[0, 1], [2]]),
    "same COUPLE": ([P(45), P(46), P(20, 0, True)], None, {"relation_type": {2025: "COUPLE"}}, [[0, 1], [2]]),
    "same claimant flags": ([P(45, is_claimant_or_partner={2025: True}), P(46, is_claimant_or_partner={2025: True}), P(20, 0, True, is_claimant_or_partner={2025: False})], None, {}, [[0, 1], [2]]),
    "couple 0, son 22 earning 25k, child 8": ([P(45), P(46), P(22, 25000), P(8)], None, {}, [[0, 1, 3], [2]]),
    "couple 60k/0, son 22 25k, child 8": ([P(45, 60000), P(46), P(22, 25000), P(8)], None, {}, [[0, 1, 3], [2]]),
    "renters couple 30k/0+son 25k": ([P(45, 30000), P(46), P(22, 25000)], [H(0, 1, 2, rent=6000, ct=1200)], {}, [[0, 1], [2]]),
    "pensioners 70 68+son 40 25k": ([P(70), P(68), P(40, 25000)], None, {}, [[0, 1], [2]]),
    "couple+mother 80, 30k": ([P(45, 30000), P(46), P(80)], None, {}, [[0, 1], [2]]),
    "flatmates": ([P(30), P(31), P(32)], None, {}, [[0], [1], [2]]),
    "homes mum+child8|dad": ([P(35), P(8), P(36)], [H(0, 1), H(2)], {}, [[0, 1], [2]]),
    "homes couple 40k/0|single": ([P(35, 40000), P(36), P(50)], [H(0, 1), H(2)], {}, [[0, 1], [2]]),
    "homes couple 0/0|couple": ([P(35), P(36), P(50), P(51)], [H(0, 1), H(2, 3)], {}, [[0, 1], [2, 3]]),
    "homes a|b is_couple": ([P(35), P(36)], [H(0), H(1)], {"is_couple": {2025: True}}, [[0], [1]]),
    "home list leaves out child 8": ([P(35), P(8)], [H(0)], {}, [[0, 1]]),
    "home list leaves out partner, 40k/0": ([P(35, 40000), P(36)], [H(0)], {}, [[0, 1]]),
}


@pytest.mark.parametrize("part", range(3))
def test_b_hard(part):
    out = [f"PART {part}: [family sizes, home sizes, UC, net by home]"]
    for k, (ps, homes, flags, truth) in list(HARD.items())[part::3]:
        people = {str(i): p for i, p in enumerate(ps)}
        homes = homes or [H(*range(len(ps)))]
        sit = {"people": people, "households": {f"h{i}": {**h, "members": [str(m) for m in h["members"]]} for i, h in enumerate(homes)}}
        L = {**sit, "benunits": {f"u{i}": {**(flags if not i else {}), "members": [str(m) for m in t]} for i, t in enumerate(truth)}}
        if "leaves out" in k: L["households"] = {"h0": {**homes[0], "members": list(people)}}
        E = {**sit, "benunits": {"f": flags}}
        out.append(f"{k}\n     listed {run(L)}\n     main   {run(E, main=True)}\n     branch {run(E)}")
    pytest.fail("\n".join(out))


def test_c_odd():
    out = ["ODD"]
    a, b = {"age": 30}, {"age": 31}
    two = {"a": a, "b": b}
    f = {"f": {}}
    rows = {
        "empty list family+home": {"people": two, "benunits": {"f": {"members": []}}, "households": {"h": {"members": []}}},
        "home leaves b out": {"people": two, "benunits": f, "households": {"h": {"members": ["a"]}}},
        "home string": {"people": two, "benunits": f, "households": {"h": {"members": "a"}}},
        "one home all, one none": {"people": two, "benunits": f, "households": {"h": {"members": ["a", "b"]}, "g": {}}},
        "two homes none": {"people": two, "benunits": f, "households": {"h": {}, "g": {}}},
        "homes {}": {"people": two, "benunits": f, "households": {}},
        "no homes key": {"people": two, "benunits": f},
        "family None members": {"people": two, "benunits": {"f": {"members": None}}},
        "home None members": {"people": two, "benunits": f, "households": {"h": {"members": None}}},
        "home tuple": {"people": two, "benunits": f, "households": {"h": {"members": ("a",)}}},
        "int names, int members": {"people": {1: a, 2: b}, "benunits": f, "households": {"h": {"members": [1]}, "g": {"members": 2}}},
        "np.int64 members": {"people": {1: a, 2: b}, "benunits": f, "households": {"h": {"members": [np.int64(1)]}, "g": {"members": [2]}}},
        "home unknown name": {"people": two, "benunits": f, "households": {"h": {"members": ["z"]}}},
        "home a twice": {"people": two, "benunits": f, "households": {"h": {"members": ["a", "a"]}}},
        "home a in both": {"people": two, "benunits": f, "households": {"h": {"members": ["a"]}, "g": {"members": ["a", "b"]}}},
        "person None": {"people": {"a": None, "b": b}, "benunits": f},
        "singular all": {"person": a, "benunit": {}, "household": {}},
        "singular benunit, three": {"people": {**two, "c": {"age": 40}}, "benunit": {}},
        "no benunits key, homes apart": {"people": two, "households": {"h": {"members": ["a"]}, "g": {"members": ["b"]}}},
        "benunits {}": {"people": two, "benunits": {}},
        "int family name": {"people": {**two, "c": {"age": 40}}, "benunits": {1: {}}},
        "people f, f_": {"people": {"f": a, "f_": b, "f__": {"age": 40}}, "benunits": f},
        "ages '30' text": {"people": {str(i): {"age": {2025: "30"}} for i in range(3)}, "benunits": f},
        "age 0-d array": {"people": {str(i): {"age": np.array(30)} for i in range(3)}, "benunits": f},
        "flat, no groups": {"age": 30},
    }
    for k, s in rows.items():
        m, br = run(s, main=True), run(s)
        out.append(f"{k}: " + (f"SAME {br}" if m == br else f"main {m} || branch {br}"))
    pytest.fail("\n".join(out))


def test_d_after_split():
    out = ["AFTER SPLIT"]
    fam = {"would_claim_uc": {2025: False}, "is_married": {2025: True}}
    sit = {"people": {str(i): {"age": {2025: a}, "employment_income": {2025: 9000 * i}} for i, a in enumerate((45, 46, 20))}, "benunits": {"f": fam}, "households": {"h": {}}}
    sim = Simulation(situation=sit)
    def bad(s, y=2025):
        r = []
        for v, d in s.tax_benefit_system.variables.items():
            if d.entity.key in ("benunit", "household") and d.value_type in (float, int) and d.definition_period == "year" and not any(t in v for t in ("cliff", "marginal", "relative_", "decile")):
                try: x = np.asarray(s.calculate(v, y), float)
                except Exception as e: r.append(f"{v}:{type(e).__name__}"); continue
                if not np.isfinite(x).all(): r.append(v)
        return r
    out.append(f"sizes {sim.populations['benunit'].nb_persons().tolist()} ids {list(sim.populations['benunit'].ids)} not finite: {bad(sim)[:12]}")
    out.append(f"claims {sim.calculate('would_claim_uc', 2025).tolist()} married {sim.calculate('is_married', 2025).tolist()} weights {sim.calculate('benunit_weight', 2025).tolist()} 2026 claims {sim.calculate('would_claim_uc', 2026).tolist()}")
    listed = Simulation(situation={**sit, "benunits": {"f": {**fam, "members": ["0"]}, "g": {"members": ["1"]}, "h": {"members": ["2"]}}})
    out.append(f"same not-finite names when the three are listed singly: {bad(listed) == bad(sim)}; same net {listed.calculate('household_net_income', 2025).tolist() == sim.calculate('household_net_income', 2025).tolist()}")
    c = sim.clone()
    out.append(f"clone same {c.calculate('household_net_income', 2025).tolist() == sim.calculate('household_net_income', 2025).tolist()}")
    s2 = Simulation(situation=sit); out.append(f"second same {s2.calculate('universal_credit', 2025).tolist() == sim.calculate('universal_credit', 2025).tolist()} caller unchanged {sit['benunits'] == {'f': fam} and 'members' not in fam}")
    ref = {"gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": {"2025-01-01.2026-12-31": 500}}
    try:
        s3 = Simulation(situation=sit, reform=ref); out.append(f"reform UC {s3.calculate('universal_credit', 2025).tolist()} base {sim.calculate('universal_credit', 2025).tolist()} sizes {s3.populations['benunit'].nb_persons().tolist()}")
    except Exception as e: out.append(f"reform {type(e).__name__} {e}"[:200])
    ax = Simulation(situation={**sit, "axes": [[{"name": "employment_income", "period": "2025", "min": 0, "max": 40000, "count": 3, "index": 1}]]})
    out.append(f"axes sizes {ax.populations['benunit'].nb_persons().tolist()} UC {ax.calculate('universal_credit', 2025).round(2).tolist()} claims {ax.calculate('would_claim_uc', 2025).tolist()}")
    if REAL:
        called = []
        S.complete_group_members = lambda s: called.append(1) or REAL(s)
        try:
            from policyengine_uk.data import UKSingleYearDataset; d0 = UKSingleYearDataset.from_simulation(sim, fiscal_year=2025); called.clear(); ds = Simulation(dataset=d0); same = ds.calculate("household_net_income", 2025).tolist() == sim.calculate("household_net_income", 2025).tolist()
            out.append(f"dataset: function called {len(called)} times, same {same}")
        except Exception as e: out.append(f"dataset {type(e).__name__} {e}"[:200])
        finally: S.complete_group_members = REAL
        big = {"people": {f"p{i}": {"age": 30} for i in range(20000)}, "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(20000)}, "households": {f"h{i}": {"members": [f"p{i}"]} for i in range(20000)}}
        t = time.perf_counter(); same = REAL(big) is big; out.append(f"listed 20000: same object {same}, {1e6 * (time.perf_counter() - t):.1f} microseconds")
        one = {"people": big["people"], "benunits": {"f": {"members": list(big["people"])}}}
        t = time.perf_counter(); same = REAL(one) is one; out.append(f"one listed family: same object {same}, {1e6 * (time.perf_counter() - t):.1f} microseconds")
    pytest.fail("\n".join(out))


@pytest.mark.parametrize("year", [2015, 2020, 2025, 2029])
def test_e_strict(year):
    """split by home only where each home has one person of 20 or over and otherwise only under-16s"""
    import pandas as pd, zlib
    from policyengine_uk.data import UKSingleYearDataset
    r = random.Random(year); cases = []
    for _ in range(250):
        homes = []
        for h in range(r.choice([1, 2, 2, 2, 3])):
            t = r.choice(["single", "parent", "parent", "couple", "couple+kids", "couple+grown", "flat"])
            a = r.randint(40, 62); b = max(38, a + r.randint(-5, 5))
            k = [r.randint(0, 19) for _ in range(r.randint(1, 3))]
            homes.append({"single": ([a], [0]), "parent": ([a, *k], [0] * (1 + len(k))), "couple": ([a, b], [0, 0]), "couple+kids": ([a, b, *k], [0] * (2 + len(k))), "couple+grown": ([a, b, 20], [0, 0, 1]), "flat": ([r.randint(20, 40), r.randint(20, 40)], [0, 1])}[t])
        reg = r.choice(REGIONS)
        cases.append((reg, r.choice([0, 5200]), [(a, f, [r.choice([0, 0, 9000, 20000, 60000]) if x >= 20 else 0 for x in a]) for a, f in homes]))
    res = {}; split = 0; sums = {}
    for how in ("listed", "main", "strict"):
        sit = {"people": {}, "benunits": {}, "households": {}}; hc = []; bc = 0
        for c, (reg, rent, homes) in enumerate(cases):
            ok = len(homes) > 1 and all(sum(x >= 20 for x in a) == 1 and all(x >= 20 or x < 16 for x in a) for a, f, e in homes)
            split += ok and how == "strict"; everyone = []
            for h, (a, f, e) in enumerate(homes):
                names = [f"c{c}h{h}p{i}" for i in range(len(a))]; everyone += names; hc.append(c)
                for n, x, y in zip(names, a, e): sit["people"][n] = {"age": {year: x}, "employment_income": {year: y}, "current_education": {year: edu(x)}}
                sit["households"][f"c{c}h{h}"] = {"members": names, "region": {year: reg}, "tenure_type": {year: "RENT_FROM_COUNCIL"}, "rent": {year: rent}, "council_tax": {year: 0}}
                us = [[n for n, g in zip(names, f) if g == j] for j in sorted(set(f))] if how == "listed" else [names] if how == "strict" and ok else []
                for u in us: sit["benunits"][f"b{bc}"] = {"members": u}; bc += 1
            if how == "main" or how == "strict" and not ok: sit["benunits"][f"b{bc}"] = {"members": everyone}; bc += 1
        sim = Simulation(situation=sit); res[how] = sim.calculate("household_net_income", year).astype(float)
        sums[how] = [zlib.crc32(np.asarray(sim.calculate(v, year)).tobytes()) for v in ("household_net_income", "income_tax", "national_insurance", *BVARS, "household_benefits", "benunit_weight", "household_weight")]
    T, M, F = (res[h] for h in ("listed", "main", "strict"))
    out = [f"{year}: homes {len(T)}, situations split {split}, strict further {(abs(F - T) > abs(M - T) + .02).sum()}, nearer {(abs(F - T) < abs(M - T) - .02).sum()}", f"checksum listed {zlib.crc32(str(sums['listed']).encode())} main-way {zlib.crc32(str(sums['main']).encode())}"]
    called = []
    if REAL: S.complete_group_members = lambda s: called.append(1) or REAL(s)
    try:
        d = UKSingleYearDataset(person=pd.DataFrame({"person_id": [1, 2, 3], "person_benunit_id": [1, 1, 2], "person_household_id": [1, 1, 2], "age": [40, 41, 50], "employment_income": [12000.0, 0.0, 0.0]}), benunit=pd.DataFrame({"benunit_id": [1, 2]}), household=pd.DataFrame({"household_id": [1, 2], "region": ["LONDON", "WALES"], "tenure_type": ["OWNED_OUTRIGHT"] * 2, "council_tax": [0.0, 0.0], "rent": [0.0, 0.0], "household_weight": [1.0, 2.0]}), fiscal_year=2025)
        ds = Simulation(dataset=d); out.append(f"dataset net {ds.calculate('household_net_income', 2025).tolist()} UC {ds.calculate('universal_credit', 2025).tolist()} function called {len(called)}")
    finally:
        if REAL: S.complete_group_members = REAL
    pytest.fail("\n".join(out))
