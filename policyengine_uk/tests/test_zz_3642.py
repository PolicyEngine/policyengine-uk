"""Throwaway: joint tenancies with private rent on main and here."""
import json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
import zz_homes_lib as lib

WORKER = r'''
import json, sys
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
assert policyengine_uk.__file__.startswith(sys.argv[3]), policyengine_uk.__file__
B = ["housing_benefit_non_dep_deductions", "housing_benefit_entitlement", "housing_benefit", "housing_benefit_eligible_rent", "housing_benefit_LHA_rate", "LHA_eligible",
     "housing_benefit_applicable_income", "housing_benefit_applicable_amount", "housing_benefit_eligible", "housing_benefit_non_dep_deductions_claimant_exempt", "universal_credit", "council_tax_reduction", "pension_credit", "housing_benefit_benefit_cap_reduction"]
COL = ["cost_of_living_support_payment"]
out = []
for year, homes in json.load(open(sys.argv[1])):
    sit = {"people": {}, "benunits": {}, "households": {}}
    for h, home in enumerate(homes):
        members = []
        for f, fam in enumerate(home["families"]):
            names = []
            for i, person in enumerate(fam["people"]):
                n = f"p{h}_{f}_{i}"; names.append(n)
                sit["people"][n] = {k: {year: v} for k, v in person.items()}
            sit["benunits"][f"b{h}_{f}"] = {"members": names, **{k: {year: v} for k, v in fam["inputs"].items()}}
            members += names
        sit["households"][f"h{h}"] = {"members": members, **{k: {year: v} for k, v in home["inputs"].items()}}
    sim = Simulation(situation=sit)
    res = {n: np.asarray(sim.calculate(n, year), dtype=float).tolist() for n in B}
    res["cat"] = [str(x) for x in sim.calculate("housing_benefit_LHA_category", year)]
    res["charge"] = np.asarray(sim.calculate("household_benefits_individual_non_dep_deduction", year), dtype=float).tolist()
    res["net"] = np.asarray(sim.calculate("household_net_income", year), dtype=float).tolist()
    res["col"] = sum(np.asarray(sim.calculate(n, year, map_to="household"), dtype=float) for n in COL).tolist()
    out.append(res)
json.dump(out, open(sys.argv[2], "w"))
'''

# HB (SPC) reg 55(1), (2) at 15 April of each year: top, lowest, then the floors and amounts of the bands between.
LAW = {
2015: (93.80, 14.55, [(129, 33.40), (189, 45.85), (246, 75.05), (328, 85.45), (408, 93.80)]),
2016: (94.50, 14.65, [(133, 33.65), (195, 46.20), (253, 75.60), (338, 86.10), (420, 94.50)]),
2017: (95.45, 14.80, [(136, 34.00), (200, 46.65), (259, 76.35), (346, 86.95), (430, 95.45)]),
2018: (98.30, 15.25, [(139, 35.00), (204, 48.05), (265, 78.65), (354, 89.55), (439, 98.30)]),
2019: (100.65, 15.60, [(143, 35.85), (209, 49.20), (272, 80.55), (363, 91.70), (451, 100.65)]),
2020: (102.35, 15.85, [(149, 36.45), (217, 50.05), (283, 81.90), (377, 93.25), (469, 102.35)]),
2021: (102.85, 15.95, [(149, 36.65), (217, 50.30), (283, 82.30), (377, 93.70), (469, 102.85)]),
2022: (106.05, 16.45, [(154, 37.80), (224, 51.85), (292, 84.85), (389, 96.60), (484, 106.05)]),
2023: (116.75, 18.10, [(162, 41.60), (236, 57.10), (308, 93.40), (410, 106.35), (511, 116.75)]),
2024: (124.55, 19.30, [(176, 44.40), (256, 60.95), (334, 99.65), (445, 113.50), (554, 124.55)]),
2025: (126.65, 19.65, [(183, 45.15), (266, 62.00), (348, 101.35), (463, 115.45), (577, 126.65)]),
2026: (131.45, 20.40, [(192, 46.85), (279, 64.35), (365, 105.20), (485, 119.85), (605, 131.45)]),
}

def charge(year, works, weekly):
    top, low, bands = LAW[year]
    got = low
    if works:
        for floor, amount in bands:
            if weekly >= floor: got = amount
    return Fraction(str(got)) * 100

def whole(x):
    w = x / 52 * 100
    return Fraction(round(w)) if abs(w - round(w)) < 1e-3 else Fraction(w)

def penny(x):
    return int(x + Fraction(1, 2))

BRMA = {"SOUTH_EAST": ["MAIDSTONE", "GUILDFORD"], "LONDON": ["INNER_SOUTH_EAST_LONDON", "CENTRAL_LONDON"], "NORTH_EAST": ["TYNESIDE", "DURHAM"], "YORKSHIRE": ["BARNSLEY"], "SOUTH_WEST": ["PLYMOUTH"],
        "SCOTLAND": ["LOTHIAN", "GREATER_GLASGOW"], "WALES": ["CARDIFF", "BLAENAU_GWENT", "TAFF_RHONDDA"], "NORTHERN_IRELAND": ["BELFAST", "NORTH_NI", "LOUGH_NEAGH_LOWER"]}
NATIONS = [["SOUTH_EAST", "LONDON", "NORTH_EAST", "YORKSHIRE", "SOUTH_WEST"], ["SCOTLAND"], ["WALES"], ["NORTHERN_IRELAND"]]

def draw(rng, year, k):
    def pick(x): return x[int(rng.integers(len(x)))]
    region = pick(NATIONS[k % 4]); brma = pick(BRMA[region])
    n = int(rng.choice([2, 2, 2, 3, 4])); working_age = rng.random() < 0.25
    fams = []; plan = []
    lodger = rng.random() < 0.3
    for i in range(n):
        rent = int(rng.choice([0, 1, 1, 1, 1, 1, 1, 1, 1, 1])) * int(rng.integers(5, 160)) * 100
        if rng.random() < 0.2: rent = rent + int(rng.integers(0, 100)) + int(rng.integers(0, 100)) / 100
        rent = round(rent, 2)
        lodging = int(rng.integers(5, 30)) * 100 if i and rng.random() < 0.08 else 0
        age = int(rng.integers(36, 60)) if working_age else int(rng.integers(70, 90))
        couple = rng.random() < 0.3
        exempt = rng.random() < 0.06 and not working_age
        people = [dict(age=age, is_claimant_or_partner=True, is_liable_for_household_rent=True, is_household_head=i == 0)]
        if couple: people.append(dict(age=age, is_claimant_or_partner=True, is_liable_for_household_rent=True, is_household_head=False))
        if working_age: people[0]["housing_benefit_reported"] = 3000.0
        elif rng.random() < 0.6: people[0]["state_pension"] = float(rng.integers(3000, 14000))
        if lodging: people[0]["rent_paid_as_lodger"] = lodging
        if exempt: people[0]["aa_category"] = "HIGHER"
        own = rng.random() < 0.06
        if own: people.append(dict(age=30, is_claimant_or_partner=False, is_liable_for_household_rent=False, is_household_head=False))
        fams.append(dict(people=people, inputs=dict(benunit_rent=rent + lodging, would_claim_uc=False)))
        plan.append(dict(rent=int(round(rent * 100)), exempt=exempt, liable=1 + couple))
        if own: plan[-1]["own"] = True
    others = []
    for _ in range(int(rng.choice([1, 1, 2, 3]))):
        kind = "commercial" if lodger else "ordinary"; lodger = False
        who = pick(["EVERY_JOINT_OCCUPIER", "EVERY_JOINT_OCCUPIER", "HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"])
        couple = rng.random() < 0.2
        people = []; pay = []
        for j in range(2 if couple else 1):
            p = float(pick([0, 0, 6000, 9000, 12000, 16000, 22000, 27000, 40000]) + int(rng.integers(0, 900)) * (rng.random() < 0.8))
            if p < 5000: p = 0.0
            pay.append(p)
            people.append(dict(age=int(rng.integers(26, 60)), is_claimant_or_partner=True, is_liable_for_household_rent=False, is_household_head=False, employment_income=p, hours_worked=1900.0 if p else 0.0))
        inputs = dict(benunit_rent=0, non_dependant_normally_resides_with=who, would_claim_uc=False)
        if kind == "commercial":
            people[0].update(rent_paid_as_lodger=2000, householder_rent_agreement_type="COMMERCIAL"); inputs["benunit_rent"] = 2000
        fams.append(dict(people=people, inputs=inputs)); others.append(dict(kind=kind, who=who, pay=pay))
    bill = sum(p["rent"] for p in plan) / 100
    home = dict(rent=bill, tenure_type="RENT_PRIVATELY", region=region, brma=brma)
    return dict(families=fams, inputs=home, plan=plan, others=others)

def shares(home, who, kind):
    n = len(home["plan"])
    if kind == "commercial": s = [] if who == "HOUSEHOLD_HEAD_FAMILY" else list(range(1, n))
    else: s = {"EVERY_JOINT_OCCUPIER": list(range(n)), "HOUSEHOLD_HEAD_FAMILY": [0], "OTHER_JOINT_OCCUPIERS": list(range(1, n))}[who]
    total = sum(home["plan"][i]["rent"] for i in s)
    w = {i: home["plan"][i]["rent"] if total else home["plan"][i]["liable"] for i in s}
    total = sum(w.values())
    return {i: Fraction(w[i], total) for i in s if total}

def law(home, year, own_charge, other_charges):
    """Reg 74 or 55, (1) to (3) and (5): yearly pence for each tenant family."""
    due = [0] * len(home["plan"])
    pools = [("EVERY_JOINT_OCCUPIER", "ordinary", own_charge)] * sum("own" in p for p in home["plan"])
    pools += [(o["who"], o["kind"], c) for o, c in zip(home["others"], other_charges)]
    for who, kind, c in pools:
        for i, s in shares(home, who, kind).items(): due[i] += (penny(c * s) if s < 1 else float(c)) * 52
    return [0 if p["exempt"] else d for p, d in zip(home["plan"], due)]

def award(elig, ded, inc, aa):
    a = elig - ded - max(0.0, inc - aa) * 0.65
    return 0.0 if round(a / 52 + 1e-9, 2) < 0.5 else a

def run(tree, jobs):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); (d / "w.py").write_text(WORKER); (d / "i.json").write_text(json.dumps(jobs))
        r = subprocess.run([sys.executable, str(d / "w.py"), str(d / "i.json"), str(d / "o.json"), str(tree)], cwd=d, env={**os.environ, "PYTHONPATH": str(tree)}, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-2500:]
        return json.loads((d / "o.json").read_text())

T = lambda **k: dict(dict(age=75, is_claimant_or_partner=True, is_liable_for_household_rent=True, is_household_head=False), **k)
S = lambda **k: dict(dict(age=30, is_claimant_or_partner=True, is_liable_for_household_rent=False, is_household_head=False), **k)
F = lambda *p, **i: dict(people=list(p), inputs=i)
def H(rent, *f, tenure="RENT_FROM_COUNCIL", **k):
    f[0]["people"][0]["is_household_head"] = True
    return dict(families=list(f), inputs=dict(rent=rent, tenure_type=tenure, **k))
TOP = dict(employment_income=40000.0, hours_worked=1900.0)
def named():
    small = "OTHER_JOINT_OCCUPIERS"
    c = {}
    for label, adults, kw in (("three no pay", 3, {}), ("one at top", 1, TOP), ("two at top", 2, TOP)):
        for r in (None, small, "HOUSEHOLD_HEAD_FAMILY"):
            c[f"row1 {label} residence {r}"] = H(12000, F(T(), benunit_rent=11900), F(T(), benunit_rent=100), *[F(S(**kw), **({"non_dependant_normally_resides_with": r} if r else {})) for _ in range(adults)])
    for label, kw in (("no pay", {}), ("top", TOP)):
        c[f"row2 {label} family total"] = H(12000, F(T(), T(age=30, is_claimant_or_partner=False), benunit_rent=11900), F(T(), benunit_rent=100), F(S(**kw)))
        c[f"row2 {label} own rents"] = H(12000, F(T(personal_rent=4000), T(age=30, is_claimant_or_partner=False, personal_rent=7900), benunit_rent=11900), F(T(personal_rent=100), benunit_rent=100), F(S(**kw)))
        c[f"row2 {label} equal rents"] = H(12000, F(T(personal_rent=5950), T(age=30, is_claimant_or_partner=False, personal_rent=5950), benunit_rent=11900), F(T(personal_rent=100), benunit_rent=100), F(S(**kw)))
        c[f"row2 {label} separate units"] = H(12000, F(T(), benunit_rent=4000), F(T(age=30), benunit_rent=7900), F(T(), benunit_rent=100), F(S(**kw)))
        c[f"row2 {label} couple total"] = H(12000, F(T(), T(), benunit_rent=11900), F(T(), benunit_rent=100), F(S(**kw)))
        c[f"row2 {label} couple 4000 7900"] = H(12000, F(T(personal_rent=4000), T(personal_rent=7900), benunit_rent=11900), F(T(personal_rent=100), benunit_rent=100), F(S(**kw)))
        c[f"row2 {label} claimant owes 100"] = H(12000, F(T(personal_rent=100), T(age=30, is_claimant_or_partner=False, personal_rent=11800), benunit_rent=11900), F(T(personal_rent=100), benunit_rent=100), F(S(**kw)))
    L = dict(rent_paid_as_lodger=2000, householder_rent_agreement_type="COMMERCIAL")
    c["row3 family totals"] = H(12000, F(T(), benunit_rent=11520), F(T(rent_paid_as_lodger=2000), benunit_rent=2120), F(T(rent_paid_as_lodger=2000), benunit_rent=2360), F(S(**L)))
    c["row3 own rents"] = H(12000, F(T(personal_rent=11520), benunit_rent=11520), F(T(rent_paid_as_lodger=2000, personal_rent=2120), benunit_rent=2120), F(T(rent_paid_as_lodger=2000, personal_rent=2360), benunit_rent=2360), F(S(personal_rent=2000, **L)))
    c["row3 no lodging by tenants"] = H(12000, F(T(), benunit_rent=11520), F(T(), benunit_rent=120), F(T(), benunit_rent=360), F(S(**L)))
    # Rent that changes within the year: the year, then each half at its yearly rate.
    for label, kw in (("no pay", {}), ("top", TOP)):
        c[f"part two adults {label} falling bill year"] = H(12000, F(T(), benunit_rent=60), F(T(), benunit_rent=11940), F(S(**kw)), F(S(**kw)))
        c[f"part two adults {label} falling bill half 1"] = H(23880, F(T(), benunit_rent=0), F(T(), benunit_rent=23880), F(S(**kw)), F(S(**kw)))
        for name, a, b in (("constant bill year", 3000, 9000), ("constant bill half 1", 6000, 6000), ("constant bill half 2", 0, 12000), ("changing bill year", 3000, 9000), ("changing bill half 1", 0, 12000), ("changing bill half 2", 6000, 6000),
                           ("falling bill year", 60, 11940), ("falling bill half 1", 0, 23880), ("falling bill half 2", 120, 0)):
            c[f"part {label} {name}"] = H(a + b, F(T(), benunit_rent=a), F(T(), benunit_rent=b), F(S(**kw)))
    return c

def test_wide():
    main = lib.main_tree(); years = list(range(2015, 2031)); EACH = 28
    drawn = {}
    for y in years:
        rng = np.random.default_rng(36420 + y); drawn[y] = [draw(rng, y, k) for k in range(EACH)]
    cases = named(); names = list(cases)
    tasks = [(t, [[y, drawn[y]] for y in years[k::4]]) for k in range(4) for t in (lib.ROOT, main)] + [(t, [[2026, [cases[n]]] for n in names]) for t in (lib.ROOT, main)] + [(t, [[y, [drawn[y][0]]] for y in years]) for t in (lib.ROOT, main)]
    with ThreadPoolExecutor(4) as pool: got = list(pool.map(lambda a: run(*a), tasks))
    C = {}; bad = []; ten = []; worst = {}
    def count(k, n=1): C[k] = C.get(k, 0) + n
    try:
        for k in range(4):
            for y, new, old in zip(years[k::4], got[2 * k], got[2 * k + 1]):
                if not np.allclose(new["council_tax_reduction"], old["council_tax_reduction"], atol=.005): bad.append(("council tax reduction moved", y))
                f = p = 0
                for h, home in enumerate(drawn[y]):
                    nation = {"SCOTLAND": "Scotland", "WALES": "Wales", "NORTHERN_IRELAND": "NI"}.get(home["inputs"]["region"], "England")
                    n = len(home["plan"]); m = len(home["families"]); own = None; ch = []
                    q = p
                    for g, fam in enumerate(home["families"]):
                        size = len(fam["people"])
                        if g < n:
                            if "own" in home["plan"][g]: own = whole(new["charge"][q + size - 1])
                        else: ch.append(max(whole(x) for x in new["charge"][q:q + size]))
                        q += size
                    if y in LAW:
                        if own is not None:
                            if own != charge(y, False, 0): bad.append(("own charge", y, nation, float(own)))
                            own = charge(y, False, 0)
                        hand = [charge(y, sum(o["pay"]) > 0, sum(o["pay"]) / 52) for o in home["others"]]
                        if [a for a, o in zip(hand, home["others"]) if shares(home, o["who"], o["kind"])] != [a for a, o in zip(ch, home["others"]) if shares(home, o["who"], o["kind"])]: bad.append(("charge", y, nation, [float(x) for x in hand], [float(x) for x in ch], [o["pay"] for o in home["others"]]))
                        count("homes with charges from the regulations"); ch = hand
                    assert new["charge"][p:q] == old["charge"][p:q]
                    due = law(home, y, own or 0, ch)
                    moved = nearer = further = 0; dhb = 0; rows = []
                    for i in range(m):
                        j = f + i
                        for v in ("housing_benefit_eligible_rent", "housing_benefit_LHA_rate", "LHA_eligible", "housing_benefit_applicable_income", "housing_benefit_applicable_amount", "universal_credit", "pension_credit"):
                            if abs(new[v][j] - old[v][j]) > .005: bad.append(("moved", v, y, h, i, old[v][j], new[v][j]))
                        dn, do = new["housing_benefit_non_dep_deductions"][j], old["housing_benefit_non_dep_deductions"][j]
                        dhb += new["housing_benefit"][j] - old["housing_benefit"][j]
                        if i >= n:
                            if dn or do: bad.append(("non-dependant charged", y, h, i, do, dn))
                            continue
                        L = due[i] / 100; count("tenant families")
                        if abs(dn - L) > .02: bad.append(("deduction", y, nation, h, i, "main", round(do, 2), "new", round(dn, 2), "law", L, home["plan"], home["others"]))
                        else: count("deductions right now")
                        if abs(do - L) <= .02: count("deductions right on main")
                        if abs(dn - L) > abs(do - L) + .02: further += 1
                        if abs(dn - L) < abs(do - L) - .02: nearer += 1
                        if new["housing_benefit_eligible"][j]:
                            elig = min(new["housing_benefit_eligible_rent"][j], new["housing_benefit_LHA_rate"][j]) if new["LHA_eligible"][j] else new["housing_benefit_eligible_rent"][j]
                            A = award(elig, L, new["housing_benefit_applicable_income"][j], new["housing_benefit_applicable_amount"][j])
                            en, eo = new["housing_benefit_entitlement"][j], old["housing_benefit_entitlement"][j]
                            count("claims"); capped = new["housing_benefit_LHA_rate"][j] < new["housing_benefit_eligible_rent"][j]; count("claims capped by the LHA rate", int(capped))
                            if abs(en - A) > .06: bad.append(("award", y, nation, h, i, "main", eo, "new", en, "law", A))
                            if abs(eo - A) <= .06: count("awards right on main")
                            if abs(en - A) <= .06: count("awards right now")
                            if abs(en - A) > abs(eo - A) + .06: bad.append(("award further", y, h, i, eo, en, A))
                            if abs(en - eo) > .06:
                                count("awards moved"); count("awards moved, capped", int(capped))
                                for key, val in (("largest rise", en - eo), ("largest fall", eo - en)):
                                    if val > worst.get(key, (0,))[0]: worst[key] = (round(val, 2), y, nation, h, i, round(eo, 2), round(en, 2), round(A, 2))
                            rows.append((i, round(new["housing_benefit_eligible_rent"][j], 2), new["cat"][j], round(new["housing_benefit_LHA_rate"][j] / 52, 2), round(do, 2), round(dn, 2), L, round(max(0, new["housing_benefit_applicable_income"][j] - new["housing_benefit_applicable_amount"][j]) * .65, 2), round(eo, 2), round(en, 2), round(A, 2)))
                        if abs(dn - do) > .02: moved += 1
                    hh = (new["net"][h] - new["col"][h]) - (old["net"][h] - old["col"][h])
                    if abs(hh - dhb) > .1: bad.append(("net income", y, h, hh, dhb))
                    count("homes"); count(nation); count("homes with a commercial lodger", int(any(o["kind"] == "commercial" for o in home["others"]))); count("homes with restricted residence", int(any(o["who"] != "EVERY_JOINT_OCCUPIER" for o in home["others"])))
                    count("homes with both", int(any(o["kind"] == "commercial" for o in home["others"]) and any(o["who"] != "EVERY_JOINT_OCCUPIER" for o in home["others"])))
                    count("homes with both on one lodger", int(any(o["kind"] == "commercial" and o["who"] != "EVERY_JOINT_OCCUPIER" for o in home["others"])))
                    if moved: count("homes moved")
                    if further: count("homes with a family further")
                    if nearer and not further: count("homes nearer")
                    if moved and y in LAW and len([t for t in ten if t[1] == nation]) < 3 and rows and any(r[8] != r[9] for r in rows):
                        ten.append((y, nation, h, home["inputs"]["brma"], [x["rent"] / 100 for x in home["plan"]], [x["exempt"] for x in home["plan"]], ["own" in x for x in home["plan"]], home["others"], [float(c) / 100 for c in ch], rows))
                    f += m; p = q
                assert f == len(new["housing_benefit"]) and p == len(new["charge"])
        for w in range(2):   # one home alone gives what it gives among the others
            for i, y in enumerate(years):
                solo = got[10 + w][i]; k = i % 4; full = got[2 * k + w][years[k::4].index(y)]
                for v in ("housing_benefit_non_dep_deductions", "housing_benefit"):
                    assert np.allclose(solo[v], full[v][:len(solo[v])], atol=.01), (y, v)
    except Exception:
        import traceback; bad.insert(0, traceback.format_exc()[-1500:])
    import base64, zlib
    text = []; P = lambda *a: text.append(" ".join(map(str, a)))
    P("COUNTS", json.dumps(C)); P("LARGEST", worst); P("BAD", len(bad)); [P("  ", b) for b in bad[:60]]
    for t in ten: P("HAND", t)
    for i, n in enumerate(names):
        a, b = got[9][i], got[8][i]
        r = lambda z, v: [round(x, 2) for x in z[v]]
        P("CASE", n, "| ded main", r(a, "housing_benefit_non_dep_deductions"), "now", r(b, "housing_benefit_non_dep_deductions"), "| HB main", r(a, "housing_benefit"), "now", r(b, "housing_benefit"))
    code = base64.b64encode(zlib.compress("\n".join(text).encode(), 9)).decode()
    for k in range(0, len(code), 380): print("Z:" + code[k:k + 380])
    raise AssertionError("table")
