"""Throwaway check: homes drawn afresh, beside main and the law."""
import datetime, itertools, json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
import zz_homes_lib as lib

WORKER = r'''
import json, sys, itertools
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
from policyengine_uk.programs import budget_variables_in_effect
assert policyengine_uk.__file__.startswith(sys.argv[3])
year, kinds, law = json.load(open(sys.argv[1]))
NAMES = ["household_net_income", "hbai_household_net_income", "universal_credit", "tax_free_childcare", "childcare_grant", "warm_home_discount", "council_tax_reduction"]
CHOICE, ELEMENT = "forgoes_universal_credit_for_tax_free_childcare", "uc_individual_disabled_child_element"
def build(homes):
    sit, fams, flat = {"people": {}, "benunits": {}, "households": {}}, [], []
    for h, home in enumerate(homes):
        members = []
        for f, fam in enumerate(home["families"]):
            names = []
            for i, p in enumerate(fam["people"]):
                n = f"p{h}_{f}_{i}"; names.append(n); flat.append(p)
                sit["people"][n] = {k: {year: v} for k, v in p.items()}
            sit["benunits"][f"b{h}_{f}"] = {"members": names, **{k: {year: v} for k, v in fam["inputs"].items()}}
            fams.append((h, f)); members += names
        sit["households"][f"h{h}"] = {"members": members, **{k: {year: v} for k, v in home["inputs"].items()}}
    return sit, fams, flat
def read(sim, all_=False):
    names = list(NAMES)
    if all_:
        P = sim.tax_benefit_system.parameters(year)
        names += [n for t in ("benefit", "tax") for n in budget_variables_in_effect(t, P) if n not in names]
    r = {n: np.asarray(sim.calculate(n, year, map_to="household"), dtype=float).round(4).tolist() for n in names}
    r["choice"] = np.asarray(sim.calculate(CHOICE, year)).astype(int).tolist()
    r["element"] = np.asarray(sim.calculate(ELEMENT, year), dtype=float).round(4).tolist()
    return r
out = {}
for kind, homes in kinds.items():
    sit, fams, flat = build(homes); sim = Simulation(situation=sit)
    res = {"as_is": read(sim, True), "fams": fams}
    if law:
        child = np.asarray(sim.calculate("is_child_or_qualifying_young_person_for_universal_credit", year)) & ~np.asarray(sim.calculate("is_uc_claimant", year))
        amount = float(sim.tax_benefit_system.parameters(f"{year}-04-06").gov.dwp.universal_credit.elements.child.disabled.amount)
        CARE = ("dla_sc_category", "dla_m_category", "pip_dl_category", "pip_m_category")
        on = np.array([any(p.get(k, "NONE") != "NONE" for k in CARE) or bool(p.get("is_disabled_for_benefits")) for p in flat])
        high = np.array([p.get("dla_sc_category") == "HIGHER" or p.get("pip_dl_category") == "ENHANCED" or bool(p.get("is_blind")) for p in flat])
        el = (child & on & ~high) * amount * 12
        res["law_element"] = el.round(4).tolist(); combos = {}
        for combo in itertools.product((False, True), repeat=2):
            s = Simulation(situation=sit); s.set_input(ELEMENT, year, el); s.set_input(CHOICE, year, np.array([combo[min(f, 1)] and True for h, f in fams]))
            c = read(s)
            c["T"] = np.asarray(s.calculate("tax_free_childcare_without_universal_credit", year), dtype=float).round(4).tolist()
            c["A"] = (np.asarray(s.calculate("uc_maximum_amount", year), dtype=float) - np.asarray(s.calculate("uc_income_reduction", year), dtype=float)).tolist()
            c["claims"] = np.asarray(s.calculate("claims_universal_credit", year)).astype(int).tolist()
            c["elig"] = np.asarray(s.calculate("tax_free_childcare_eligible_without_universal_credit", year)).astype(int).tolist()
            combos["%d%d" % combo] = c
        res["combos"] = combos
        if kind == "plain":   # each home alone gives what it gives among the others
            alone = []
            for h in range(0, len(homes), 8):
                s1, _, _ = build([homes[h]]); r = read(Simulation(situation=s1))
                alone.append([h] + [r[n][0] for n in NAMES])
            res["alone"] = alone
    out[kind] = res
json.dump(out, open(sys.argv[2], "w"))
'''
REGIONS = ["LONDON", "SOUTH_WEST", "EAST_MIDLANDS", "SCOTLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
NET = "household_net_income"

def draw(rng, year, kind):
    pick = lambda x: x[int(rng.integers(len(x)))]
    region = pick(REGIONS); fams = []
    for f in range(2 if rng.random() < .3 else 1):
        spend_level = pick([0, 3000, 6000, 9999, 10001, 14000, 20001])
        lone = rng.random() < .55
        base = float(rng.integers(8000, 78000))
        head = dict(age=int(rng.integers(21, 66)), is_parent=True, is_claimant_or_partner=True, hours_worked=1800)
        t = rng.random()
        if t < .72: head["employment_income"] = base
        elif t < .82: head.update(employment_income=base * .6, self_employment_income=base * .4)
        elif t < .9: head["self_employment_income"] = base * .8
        elif t < .95: head.update(employment_income=base, self_employment_income=-float(rng.integers(200, 9000)))
        else: head["hours_worked"] = 0
        if rng.random() < .2: head["employee_pension_contributions"] = float(rng.integers(200, 4000))
        if rng.random() < .15: head["savings_interest_income"] = float(rng.integers(20, 2500))
        if rng.random() < .1: head["dividend_income"] = float(rng.integers(100, 3000))
        if rng.random() < .06: head["pip_dl_category"] = pick(["STANDARD", "ENHANCED"])
        people = [head]
        if not lone:
            people.append(dict(age=int(rng.integers(21, 69)), employment_income=float(pick([0, 7000, 11000, 16500, 24000])), hours_worked=900, is_parent=True, is_claimant_or_partner=True))
        for _ in range(int(rng.integers(1, 5))):
            age = int(rng.integers(0, 19)); born = (year - age) * 10000 + int(rng.integers(1, 4)) * 100 + int(rng.integers(1, 29))
            kid = dict(age=age, date_of_birth=born, is_parent=False, is_claimant_or_partner=False)
            if age < 16: kid["childcare_expenses"] = float(pick([0, spend_level, spend_level / 2]))
            if age >= 16: kid.update(is_in_non_advanced_education=True, age_started_or_accepted_current_education_or_training=16)
            r = rng.random()
            if r < .5 and age < 16: kid.update(pick([dict(dla_sc_category="LOWER"), dict(dla_sc_category="MIDDLE"), dict(dla_sc_category="HIGHER"), dict(dla_sc_category="HIGHER")] + ([dict(dla_m_category="LOWER")] if age >= 5 else []) + ([dict(dla_m_category="HIGHER")] if age >= 3 else [])))
            elif r < .5: kid.update(pick([dict(pip_dl_category="STANDARD"), dict(pip_dl_category="ENHANCED"), dict(pip_m_category="STANDARD"), dict(armed_forces_independence_payment=12000.0)]))
            elif r < .55: kid["is_disabled_for_benefits"] = True
            elif r < .58: kid["is_blind"] = True
            people.append(kid)
        if rng.random() < .1: people.append(dict(age=int(rng.integers(20, 30)), employment_income=float(pick([0, 9000, 21000])), is_parent=False, is_claimant_or_partner=False))
        inputs = dict(would_claim_uc=bool(rng.random() < .8), would_claim_tfc=bool(rng.random() < .95))
        if kind == "quarters": inputs["tax_free_childcare_eligible_declaration_periods"] = int(pick([1, 2, 3]))
        fams.append(dict(people=people, inputs=inputs))
    if len(fams) == 1 and rng.random() < .15:
        inp = dict(tax_free_childcare_eligible_declaration_periods=1) if kind == "quarters" else {}
        fams.append(dict(people=[dict(age=int(rng.integers(67, 88)), state_pension=float(rng.integers(4000, 11000)), private_pension_income=float(pick([0, 3000])), is_parent=False, is_claimant_or_partner=True)], inputs=inp))
    home = dict(region=region, council_tax=float(rng.integers(800, 2600)))
    if rng.random() < .1: home["savings"] = float(rng.integers(1000, 15500))
    if rng.random() < .5: home.update(rent=float(rng.integers(3000, 13000)), tenure_type=pick(["RENT_PRIVATELY", "RENT_FROM_COUNCIL"]))
    return dict(families=fams, inputs=home)

def go(a):
    tree, payload = a
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); (d / "w.py").write_text(WORKER); (d / "i.json").write_text(json.dumps(payload))
        r = subprocess.run([sys.executable, str(d / "w.py"), str(d / "i.json"), str(d / "o.json"), str(tree)], cwd=d, env={**os.environ, "PYTHONPATH": str(tree)}, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-2500:]
        return json.loads((d / "o.json").read_text())

def own_top_up(p, year):
    """The regulations' amount for a child on no part-year entry, 2019-20 on."""
    dis = any(p.get(k, "NONE") != "NONE" for k in ("dla_sc_category", "dla_m_category", "pip_dl_category", "pip_m_category")) or p.get("is_disabled_for_benefits") or p.get("is_blind") or p.get("armed_forces_independence_payment")
    b = p["date_of_birth"]; birthday = b % 10000; y = b // 10000 + (16 if dis else 11) - 1 + 1
    # 1 September following the 11th (16th) birthday
    turn = b // 10000 + (16 if dis else 11) if True else 0
    y = turn + (1 if birthday >= 901 else 0)
    s = datetime.date(y, 9, 1); last = s + datetime.timedelta(days=(5 - s.weekday()) % 7)
    a, z = datetime.date(year, 4, 6), datetime.date(year + 1, 4, 6)
    share = max(0, min((last + datetime.timedelta(days=1) - a).days, (z - a).days)) / (z - a).days
    return min(.2 * p.get("childcare_expenses", 0), 4000 if dis else 2000) * share

def test_wide():
    years = list(range(2015, 2031)); drawn = {}
    for y in years:
        rng = np.random.default_rng(771_000 + y); drawn[y] = dict(plain=[draw(rng, y, "plain") for _ in range(56)], quarters=[draw(rng, y, "quarters") for _ in range(12)])
    main = lib.main_tree()
    with ThreadPoolExecutor(4) as pool: got = list(pool.map(go, [(t, [y, drawn[y], t is lib.ROOT]) for y in years for t in (lib.ROOT, main)]))
    C, bad, names, loses = {}, [], {}, []
    def cnt(k, n=1): C[k] = C.get(k, 0) + n
    for i, y in enumerate(years):
        new, old = got[2 * i], got[2 * i + 1]
        for h, *vals in new["plain"]["alone"]:
            ref = [new["plain"]["as_is"][n][h] for n in ("household_net_income", "hbai_household_net_income", "universal_credit", "tax_free_childcare", "childcare_grant", "warm_home_discount", "council_tax_reduction")]
            cnt("alone same" if max(abs(a - b) for a, b in zip(vals, ref)) < .03 else "ALONE DIFFERS")
        for kind, homes in drawn[y].items():
            N, O, R = new[kind]["as_is"], old[kind]["as_is"], new[kind]; fams = R["fams"]; combos = R["combos"]
            if kind == "plain":
                for a, b in zip(N["element"], R["law_element"]): cnt("element law" if abs(a - b) < .02 else "ELEMENT OFF")
                n = 0
                for h, home in enumerate(homes):
                    for f, fam in enumerate(home["families"]):
                        b = fams.index([h, f]) if [h, f] in fams else -1
                        for p in fam["people"]:
                            T = combos["00"]["T"][n]; n += 1
                            if y >= 2019 and p.get("date_of_birth") and p["age"] < 16 and combos["00"]["elig"][b] and fam["inputs"]["would_claim_tfc"]:
                                w = own_top_up(p, y); cnt("top-up own sum" if abs(w - T) < .02 else "TOP-UP OFF")
                                if abs(w - T) >= .02 and C["TOP-UP OFF"] < 5: bad.append(f"TOPUP {y} {p} {T} own {w:.2f}")
            for h, home in enumerate(homes):
                bus = [b for b, (hh, f) in enumerate(fams) if hh == h]; cnt("homes " + kind)
                diff = {n: round(N[n][h] - O[n][h], 2) for n in N if n not in ("choice", "element") and n in O and abs(N[n][h] - O[n][h]) > .02}
                ch = [N["choice"][b] - O["choice"][b] for b in bus]
                if kind == "quarters":
                    if diff or any(ch): cnt("QUARTERS MOVED"); bad.append(f"Q {y} #{h} {diff}")
                    continue
                best = None
                for name, c in combos.items():
                    pat = [name[min(fams[b][1], 1)] == "1" for b in bus]
                    if len(bus) == 1 and name[1] == "1": continue
                    if all(not p or (c["claims"][b] and c["A"][b] > 0) for p, b in zip(pat, bus)):
                        v = (round(c[NET][h] + (0), 2), -sum(pat))
                        if best is None or v > best[0]: best = (v, pat, c)
                law = best[2]
                for k in ("household_net_income", "hbai_household_net_income", "universal_credit", "tax_free_childcare", "council_tax_reduction", "childcare_grant"):
                    a, b = abs(N[k][h] - law[k][h]), abs(O[k][h] - law[k][h])
                    if a > b + .02: cnt("FURTHER " + k); bad.append(f"FURTHER {k[:9]} {y} {home['inputs']['region'][:5]} #{h} {O[k][h]:.0f}->{N[k][h]:.0f} law {law[k][h]:.0f} net {O[NET][h]:.0f}->{N[NET][h]:.0f} law {law[NET][h]:.0f}")
                    cnt(("= law " if a < .03 else "not law ") + k[:14])
                wn, wo = [sum(bool(X["choice"][b]) != p for b, p in zip(bus, best[1])) for X in (N, O)]
                if wn > wo: cnt("CHOICE FURTHER"); bad.append(f"CHOICE {y} {home['inputs']['region'][:5]} #{h} main {[O['choice'][b] for b in bus]} now {[N['choice'][b] for b in bus]} law {best[1]} net {O[NET][h]:.0f}->{N[NET][h]:.0f} law {law[NET][h]:.0f}")
                if diff or any(ch):
                    cnt("moved")
                    for n, v in diff.items():
                        x = names.setdefault(n, [0, 0]); x[v > 0] += 1
                    if diff.get(NET, 0) < 0 or diff.get("hbai_household_net_income", 0) < 0: loses.append(f"{y} {home['inputs']['region'][:5]} #{h} {diff}")
                    benefit = any(p.get(k) for fam in home["families"] for p in fam["people"] if not p["is_parent"] for k in ("dla_sc_category", "dla_m_category", "pip_dl_category", "pip_m_category", "armed_forces_independence_payment"))
                    cnt("moved, child on a benefit" if benefit else "moved, no benefit")
                    if not benefit and C["moved, no benefit"] < 5: bad.append(f"NOBEN {y} {home['inputs']['region'][:5]} #{h} {diff}")
    text = json.dumps(C, sort_keys=True) + " || MOVES (down, up) " + json.dumps(names) + f" || LOSES {len(loses)} " + " ; ".join(loses[:14]) + " || BAD " + " ; ".join(bad[:40])
    raise AssertionError("\n" + "\n".join(["%%%" + text[i:i + 380] for i in range(0, len(text), 380)][:40]))
