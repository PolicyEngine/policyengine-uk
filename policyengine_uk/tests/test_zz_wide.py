import json, sys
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
assert policyengine_uk.__file__.startswith(sys.argv[3])
year, kinds, law = json.load(open(sys.argv[1]))
NET, HBAI, UC, TFC, GRANT = "household_net_income", "hbai_household_net_income", "universal_credit", "tax_free_childcare", "childcare_grant"
CHOICE, ELEMENT = "forgoes_universal_credit_for_tax_free_childcare", "uc_individual_disabled_child_element"
NAMES = [NET, HBAI, UC, TFC, GRANT, "warm_home_discount", "council_tax_reduction", "scottish_child_payment", "winter_heating_payment", "cost_of_living_means_tested_payment"]
LOWER = {2015: 126.11, 2016: 126.11, 2017: 126.11, 2018: 126.11, 2019: 126.11, 2020: 128.25, 2021: 128.89, 2022: 132.89, 2023: 146.31, 2024: 156.11, 2025: 158.76, 2026: 164.79}

def build(homes):
    sit = {"people": {}, "benunits": {}, "households": {}}
    flat, fams = [], []
    for h, home in enumerate(homes):
        members = []
        for f, fam in enumerate(home["families"]):
            names = []
            for i, person in enumerate(fam["people"]):
                n = f"p{h}_{f}_{i}"; names.append(n); flat.append(person)
                sit["people"][n] = {k: {year: v} for k, v in person.items()}
            sit["benunits"][f"b{h}_{f}"] = {"members": names, **{k: {year: v} for k, v in fam["inputs"].items()}}
            fams.append((h, f)); members += names
        sit["households"][f"h{h}"] = {"members": members, **{k: {year: v} for k, v in home["inputs"].items()}}
    return sit, flat, fams

def read(sim):
    r = {n: np.asarray(sim.calculate(n, year, map_to="household"), dtype=float).round(4).tolist() for n in NAMES}
    r["share"] = np.asarray(sim.calculate("tax_free_childcare_child_share_of_year", year), dtype=float).round(5).tolist()
    r["choice"] = np.asarray(sim.calculate(CHOICE, year)).astype(int).tolist()
    r["element"] = np.asarray(sim.calculate(ELEMENT, year), dtype=float).round(4).tolist()
    return r

out = {}
for kind, homes in kinds.items():
    sit, flat, fams = build(homes)
    sim = Simulation(situation=sit)
    res = {"as_is": read(sim), "fams": fams}
    if law:
        child = np.asarray(sim.calculate("is_child_or_qualifying_young_person_for_universal_credit", year)) & ~np.asarray(sim.calculate("is_uc_claimant", year))
        amount = float(sim.tax_benefit_system.parameters(f"{year}-04-06").gov.dwp.universal_credit.elements.child.disabled.amount)
        if year in LOWER: assert abs(amount - LOWER[year]) < 1e-3, amount
        # Mobility is paid from 3 (higher) and 5 (lower): SSCBA 1992 s. 73.
        on = np.array([any(p.get(k, "NONE") != "NONE" for k in ("dla_sc_category", "pip_dl_category", "pip_m_category")) or p["age"] >= {"HIGHER": 3, "LOWER": 5}.get(p.get("dla_m_category"), 99) for p in flat])
        high = np.array([p.get("dla_sc_category") == "HIGHER" or p.get("pip_dl_category") == "ENHANCED" for p in flat])
        if kind != "amounts":
            law_element = (child & on & ~high) * amount * 12
            res["law_element"] = law_element.round(4).tolist(); res["who"] = [str({k: v for k, v in p.items() if k in ("age", "dla_sc_category", "dla_m_category", "pip_dl_category", "pip_m_category")}) for p in flat]
        else:
            law_element = np.asarray(sim.calculate(ELEMENT, year), dtype=float)
        combos = {}
        for combo in itertools.product((False, True), repeat=2):
            s = Simulation(situation=sit)
            s.set_input(ELEMENT, year, law_element)
            s.set_input(CHOICE, year, np.array([combo[f] for h, f in fams]))
            c = read(s)
            c["T"] = np.asarray(s.calculate("tax_free_childcare_without_universal_credit", year, map_to="benunit"), dtype=float).tolist()
            c["A"] = (np.asarray(s.calculate("uc_maximum_amount", year), dtype=float) - np.asarray(s.calculate("uc_income_reduction", year), dtype=float)).tolist()
            c["claims"] = np.asarray(s.calculate("claims_universal_credit", year)).astype(int).tolist()
            combos["%d%d" % combo] = c
        res["combos"] = combos
    out[kind] = res
json.dump(out, open(sys.argv[2], "w"))
'''

REGIONS = ["LONDON", "NORTH_EAST"]

def draw(rng, year, kind):
    def pick(x): return x[int(rng.integers(len(x)))]
    region = pick(REGIONS); fams = []
    nf = 2 if rng.random() < 0.25 else 1
    for f in range(nf):
        student = rng.random() < 0.6
        pay = 14000 if student else float(pick([0, 9000, 16000, 24000, 30000, 36000, 40000, 44000, 48000, 52000, 56000, 62000, 75000]) + int(rng.integers(0, 3000)))
        head = dict(age=int(rng.integers(24, 58)), employment_income=pay, hours_worked=1900 if pay else 0, is_parent=True, is_claimant_or_partner=True)
        if student: head.update(childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True)
        if rng.random() < 0.1: head["self_employment_income"] = -float(rng.integers(500, 6000))
        if rng.random() < 0.15: head["savings_interest_income"] = float(rng.integers(50, 1500))
        people = [head]
        if rng.random() < 0.4:
            people.append(dict(age=int(rng.integers(24, 70)), employment_income=float(pick([0, 9000, 14000, 20000])), hours_worked=1000, is_parent=True, is_claimant_or_partner=True))
        for _ in range(int(rng.integers(1, 4))):
            age = int(rng.integers(0, 18))
            kid = dict(age=age, date_of_birth=(year - age) * 10000 + int(rng.integers(1, 4)) * 100 + int(rng.integers(1, 28)), is_parent=False, is_claimant_or_partner=False,
                       childcare_expenses=float(pick([0, 0, 2000, 5000, 10000, 15000, 20000])) if age < 16 else 0.0)
            if age >= 16: kid.update(is_in_non_advanced_education=True, age_started_or_accepted_current_education_or_training=16)
            r = rng.random()
            if r < 0.6 and kind != "amounts":
                if age < 16: kid.update(pick([dict(dla_sc_category="LOWER"), dict(dla_sc_category="MIDDLE"), dict(dla_sc_category="MIDDLE"), dict(dla_sc_category="HIGHER"), dict(dla_m_category="LOWER"), dict(dla_m_category="HIGHER"), dict(dla_sc_category="LOWER", dla_m_category="HIGHER")]))
                else: kid.update(pick([dict(pip_dl_category="STANDARD"), dict(pip_dl_category="ENHANCED"), dict(pip_m_category="STANDARD")]))
            elif r < 0.6:
                kid[pick(["dla", "pip"]) if age >= 16 else "dla"] = float(pick([400, 1534, 2500, 3988.4, 5000]))
            people.append(kid)
        if rng.random() < 0.08:
            people.append(dict(age=int(rng.integers(20, 26)), employment_income=float(pick([0, 12000])), is_parent=False, is_claimant_or_partner=False))
        inputs = dict(would_claim_uc=bool(rng.random() < 0.8))
        if rng.random() < 0.15: inputs["would_claim_uc_childcare"] = False
        if student and rng.random() < 0.8: inputs.update(WTC_childcare_element=0.0, uc_childcare_element=0.0)
        if kind == "quarters": inputs["tax_free_childcare_eligible_declaration_periods"] = int(pick([1, 2, 3, 0, 4]))
        fams.append(dict(people=people, inputs=inputs))
    if rng.random() < 0.06 and nf == 1:
        inp = {"tax_free_childcare_eligible_declaration_periods": 2} if kind == "quarters" else {}
        fams.append(dict(people=[dict(age=72, state_pension=9000.0, is_parent=False, is_claimant_or_partner=True)], inputs=inp))
    home = dict(region=region)
    if rng.random() < 0.6: home.update(rent=float(rng.integers(3000, 12000)), tenure_type="RENT_PRIVATELY")
    if rng.random() < 0.7: home["council_tax"] = float(rng.integers(900, 2400))
    return dict(families=fams, inputs=home)

def go(args):
    import os, subprocess, tempfile
    tree, payload = args
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); (d / "w.py").write_text(WORKER); (d / "i.json").write_text(json.dumps(payload))
        r = subprocess.run([sys.executable, str(d / "w.py"), str(d / "i.json"), str(d / "o.json"), str(tree)], cwd=d,
            env={**os.environ, "PYTHONPATH": str(tree)}, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-2500:]
        return json.loads((d / "o.json").read_text())

NET, HBAI, UC, TFC, GRANT = "household_net_income", "hbai_household_net_income", "universal_credit", "tax_free_childcare", "childcare_grant"

def test_wide():
    main = lib.main_tree(); seed = SEED
    SIZE = dict(categories=80, amounts=20, quarters=40)
    years = [2016, 2017, 2019, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2028, 2030]; drawn = {}
    for y in years:
        rng = np.random.default_rng(seed + y)
        drawn[y] = {k: [draw(rng, y, k) for _ in range(n)] for k, n in SIZE.items()}
    tasks = [(t, [y, drawn[y], t is lib.ROOT]) for y in years for t in (lib.ROOT, main)]
    with ThreadPoolExecutor(4) as pool: got = list(pool.map(go, tasks))
    C = {}; bad = []; ex = {}; loses = []
    def count(k, n=1): C[k] = C.get(k, 0) + n
    groups = {}
    for i, y in enumerate(years):
        new, old = got[2 * i], got[2 * i + 1]
        for kind, homes in drawn[y].items():
            N, O = new[kind]["as_is"], old[kind]["as_is"]; fams = new[kind]["fams"]; combos = new[kind]["combos"]
            by = {}
            for b, (h, f) in enumerate(fams): by.setdefault(h, []).append(b)
            if "law_element" in new[kind]:
                nq = [fam["inputs"].get("tax_free_childcare_eligible_declaration_periods") in (1, 2, 3) for home in homes for fam in home["families"] for _ in fam["people"]]
                where_ = [home["inputs"]["region"][:4] for home in homes for fam in home["families"] for _ in fam["people"]]
                for a, b, q, who, reg in zip(N["element"], new[kind]["law_element"], nq, new[kind]["who"], where_):
                    if not q: count("elements equal to the law" if abs(a - b) < .02 else "ELEMENT NOT LAW")
                    if not q and abs(a - b) >= .02 and C["ELEMENT NOT LAW"] < 8: bad.append(f"ELEMENT {y} {reg} {who} {a:.0f} law {b:.0f}")
            for h, home in enumerate(homes):
                count("homes " + kind); bus = by[h]
                q = any(fam["inputs"].get("tax_free_childcare_eligible_declaration_periods") in (1, 2, 3) for fam in home["families"])
                allq = all(fam["inputs"].get("tax_free_childcare_eligible_declaration_periods") in (1, 2, 3) for fam in home["families"])
                vals = [(k, O[k][h], N[k][h]) for k in N if k not in ("choice", "element", "share")]
                same = all(abs(a - b) < .02 for _, a, b in vals) and all(N["choice"][b] == O["choice"][b] for b in bus)
                tag = f"{y} {kind} {home['inputs']['region'][:8]} #{h}"
                if allq:
                    count("homes with 1-3 periods"); 
                    if not same: count("1-3 PERIODS MOVED"); bad.append(tag + str([(k, a, b) for k, a, b in vals if abs(a - b) > .02]))
                    continue
                # best joint choice by law
                adm = []
                for name, c in combos.items():
                    pattern = [name[fams[b][1]] == "1" for b in bus]
                    if len(bus) == 1 and name[1] == "1": continue
                    if all((not p) or (c["claims"][b] and c["A"][b] > 0 and c["T"][b] > c["A"][b]) for p, b in zip(pattern, bus)): adm.append((round(c[NET][h], 2), name, c))
                best = max(adm, key=lambda x: (x[0], x[1].count("0")))
                law = best[2]
                if not q:
                    for k in (NET, HBAI, UC, TFC):
                        dn, do = abs(N[k][h] - law[k][h]), abs(O[k][h] - law[k][h])
                        if dn > do + .02: count("FURTHER " + k); bad.append(f"{tag} FURTHER {k[:12]} main {O[k][h]:.2f} new {N[k][h]:.2f} law {law[k][h]:.2f} net {O[NET][h]:.2f}/{N[NET][h]:.2f}/{law[NET][h]:.2f} hbai {O[HBAI][h]:.2f}/{N[HBAI][h]:.2f}/{law[HBAI][h]:.2f} whd {O['warm_home_discount'][h]:.0f}/{N['warm_home_discount'][h]:.0f} grant {O[GRANT][h]:.0f}/{N[GRANT][h]:.0f}")
                        if abs(N[k][h] - law[k][h]) < .02: count("equal law " + k)
                        if abs(O[k][h] - law[k][h]) < .02: count("main equal law " + k)
                    lc = [int(best[1][fams[b][1]]) for b in bus]
                    wrong_n = sum(N["choice"][b] != c for b, c in zip(bus, lc)); wrong_o = sum(O["choice"][b] != c for b, c in zip(bus, lc))
                    if wrong_n > wrong_o: count("CHOICE FURTHER"); bad.append(f"{tag} CHOICE main {[O['choice'][b] for b in bus]} new {[N['choice'][b] for b in bus]} law {lc} net {O[NET][h]:.2f}/{N[NET][h]:.2f}/{law[NET][h]:.2f} T {[round(law['T'][b],2) for b in bus]} A {[round(law['A'][b],2) for b in bus]}")
                if same: continue
                count("MOVED"); count(f"moved {home['inputs']['region']}"); count(f"moved {y}"); count("moved " + kind)
                d = {k: b - a for k, a, b in vals}; dn = d[NET]
                spend = any(p.get("childcare_expenses", 0) > 0 for fam in home["families"] for p in fam["people"])
                if abs(d[GRANT]) > .02: g = "grant " + ("lost" if d[GRANT] < 0 else "gained") + (", topup rises" if d[TFC] > .02 else ", topup falls" if d[TFC] < -.02 else "") + (", award rises" if d[UC] > .02 else ", award falls" if d[UC] < -.02 else "")
                elif d[UC] > .02 and d[TFC] < -.02: g = "topup gives way to award"
                elif d[UC] < -.02 and d[TFC] > .02: g = "award gives way to topup"
                elif d[UC] > .02 and d[TFC] > .02: g = "both rise (two families)"
                elif d[UC] > .02: g = "award rises, " + ("childcare" if spend else "no childcare")
                elif d[TFC] > .02: g = "topup only"
                else: g = "other"
                x = groups.setdefault(g, [0, 1e9, -1e9, 0]); x[0] += 1; x[1] = min(x[1], dn); x[2] = max(x[2], dn); x[3] += dn < -.02
                for k in ("council_tax_reduction", "warm_home_discount", "winter_heating_payment", "scottish_child_payment", "cost_of_living_means_tested_payment"):
                    if d[k] > .02: count(k + " rises")
                    if d[k] < -.02: count(k + " falls"); ex.setdefault(k, f"{tag} {d[k]:.2f} uc {d[UC]:.2f} net {dn:.2f}")
                if d["council_tax_reduction"] < -.02: C["ctr largest fall"] = min(C.get("ctr largest fall", 0), round(d["council_tax_reduction"], 2))
                if d[HBAI] < -.02 and not g.startswith("grant lost"): count("HBAI LOWER"); loses.append(f"{tag} hbai {d[HBAI]:.2f} net {dn:.2f} {g}")
                if dn < -.02 and not g.startswith("grant lost"): count("NET LOWER"); loses.append(f"{tag} net {dn:.2f} { {k: round(v,2) for k, v in d.items() if abs(v) > .02} }")
    text = json.dumps(C, sort_keys=True) + " || GROUPS " + json.dumps({k: [round(z, 2) for z in v] for k, v in groups.items()}) + " || FALLS " + json.dumps(ex) + " || LOSES " + " ; ".join(loses[:25]) + " || BAD " + " ; ".join(bad[:40])
    raise AssertionError("\n" + "\n".join(["%%%" + text[i:i + 380] for i in range(0, len(text), 380)][:56]))
SEED = 5150_000
