"""Throwaway table: identifiers of people, families and homes, and listed homes."""
import hashlib, itertools, json, random
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_zz_reader_d import P, Y, show
V = ["universal_credit", "esa_income", "housing_benefit", "child_benefit", "income_tax", "national_insurance", "pension_credit", "council_tax_benefit", "benunit_weight", "household_weight", "household_net_income"]
DT = [f"{o}{s}{z}" for o in "<>" for s in "iu" for z in (1, 2, 4, 8)] + ["f2", "<f4", ">f4", "<f8", ">f8", "U5", "S5", "O", "?"]
def ids(d, n=3):
    if d == "O": return ["p", 2, 3.0][:n]
    if d == "?": return [np.True_, np.False_, "x"][:n]
    return list(np.array(["1", "2", "3"][:n] if d[0] in "US" else [1, 2, 3][:n], dtype=d))
def test_identifiers():
    T, good = [], {}
    for d in DT:
        for form in ("listed", "home empty", "both empty", "family empty", "neither", "listed raw"):
            for w in ("people", "all"):
                a, c = ids(d, 2); u, h = (ids(d, 3)[2], ids(d, 3)[2]) if w == "all" else ("fam", "home")
                s = {"people": {a: P(35, employment_income=9_000), c: P(8)}}
                m = {"members": [a, c]} if form == "listed raw" else {"members": [str(a), str(c)]}
                if form != "neither":
                    s["benunits"] = {u: {} if form in ("both empty", "family empty") else dict(m)}
                    s["households"] = {h: {} if form in ("home empty", "both empty") else dict(m)}
                good.setdefault(show(s), []).append(f"{d}:{form}:{w}")
    for k, v in good.items(): T.append(f"{len(v)} {k} <- {' '.join(v)[:330]}")
    B = 2**53
    pairs = [(B, B + 1), (np.int64(B), np.int64(B + 1)), (np.uint64(B), np.uint64(B + 1)), (float(B), B + 1), (B, np.uint64(B + 1)), (np.array([B], ">u8")[0], np.array([B + 1], ">i8")[0]), (2**64 - 1, 2**64 - 2), (np.uint64(2**64 - 1), np.uint64(2**64 - 2)), (0.1, np.float32(0.1)), (-1, 1), ("1", 1.0), ("a", "a "), ("é", "e"), (10**30, 10**30 + 1), (1e30, 2e30), (True, 2), (b"a", "a")]
    for a, b in pairs:
        for form in ("listed", "both empty", "home empty"):
            m = {"members": [str(a), str(b)]}
            s = {"people": {a: P(35), b: P(8)}, "benunits": {"f": {} if form == "both empty" else dict(m)}, "households": {"h": {} if form != "listed" else dict(m)}}
            try: k = json.dumps([str(i) for i in Simulation(situation=s).persons.ids.tolist()])
            except Exception as e: k = type(e).__name__
            T.append(f"PAIR {a!r} {b!r} {form} {k} || {show(s)[:150]}")
        s = {"people": {"x": P(35), "y": P(30)}, "benunits": {a: {"members": ["x"]}, b: {"members": ["y"]}}, "households": {a: {"members": ["x"]}, b: {"members": ["y"]}}}
        T.append(f"GROUPS {a!r} {b!r} || {show(s)[:150]}")
    for d, e in itertools.product(["<i4", ">i8", "<u8", ">f8", "<f8", "U5"], repeat=2):
        try:
            s = Simulation(situation={"people": {"a": P(30), "b": P(30)}})
            s.build_from_ids(person_id=np.array([1, 2], d), person_benunit_id=np.array([20, 10], d), person_household_id=np.array([B, B + 2], d if d[1:] in ("i8", "u8") else "i8"), benunit_id=np.array([10, 20], e), household_id=np.array([B, B + 2], e if e[1:] in ("i8", "u8", "f8") else "i8"))
            r = str([s.populations[g].members_entity_id.tolist() for g in ("benunit", "household")])
        except Exception as x: r = type(x).__name__ + str(x)[:80]
        T.append(f"FROMIDS {d}/{e} {r}")
    pytest.fail("\n".join(T), pytrace=False)
REG = ["NORTH_WEST", "LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
def test_listed_draw():
    T = []
    for y in range(2015, 2031):
        r = random.Random(36350 + y); s = {"people": {}, "benunits": {}, "households": {}}
        for h in range(120):
            home = []
            for f in range(r.choice([1, 1, 2])):
                cp = r.random() < .5; a = r.choice([17, 18, 19, 25, 40, 66, 80]); m = []
                for i in range(1 + cp): m.append((max(16, a - 3 * i), dict(employment_income=r.choice([0, 0, 12_570, 30_000]), self_employment_income=r.choice([0, -4_000, 9_000]), private_pension_income=r.choice([0, 8_000]) if a > 60 else 0)))
                for i in range(r.choice([0, 0, 1, 3])): m.append((r.choice([0, 5, 15, 18]), {}))
                n = [f"p{h}_{f}_{i}" for i in range(len(m))]
                for k, (g, x) in zip(n, m): s["people"][k] = {"age": {y: g}, **{q: {y: v} for q, v in x.items()}}
                s["benunits"][f"b{h}_{f}"] = {"members": n, **({"is_married": {y: r.random() < .5}} if cp else {})}; home += n
            s["households"][f"h{h}"] = {"members": home, "region": {y: r.choice(REG)}, "council_tax": {y: r.choice([0, 1500])}, "rent": {y: r.choice([0, 7_000])}, "tenure_type": {y: "RENT_FROM_COUNCIL"}}
        S = Simulation(situation=s); H = hashlib.sha256(); t = {}
        for v in V: x = np.asarray(S.calculate(v, y), float); H.update(np.round(x, 3).tobytes()); t[v[:6]] = round(float(x.sum()), 2)
        T.append(f"DRAW {y} {H.hexdigest()[:12]} {t['univer']} {t['househ']}")
    pytest.fail("\n".join(T), pytrace=False)
