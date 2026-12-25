import hashlib, random
import numpy as np, pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation
R = "gov.contrib.policyengine.economy.rent"
REG = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_WEST"]
YEARS = [2015, 2018, 2021, 2024, 2025, 2026, 2029]
NEW = "rent_after_contributed_change"

def homes(year, kind, up=1.0, n=90):
    """kind: uc, hb, mixed. rents are whole tens of pounds, so up=1.1 is exact"""
    r = random.Random(f"r{year}{kind}"); H = []
    m = lambda x: round(x * up, 2)
    for i in range(n):
        ten = r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY", "OWNED_OUTRIGHT"])
        rent = 0 if ten == "OWNED_OUTRIGHT" else r.choice([0, 3000, 5200, 7440, 9990, 16500, 31000])
        def ad(lo=18, hi=62): return {"age": r.randint(lo, hi), "employment_income": r.choice([0, 0, 6000, 14000, 26000, 61000]), "private_pension_income": r.choice([0, 0, 4000]), "savings_interest_income": r.choice([0, 0, 700])}
        old = kind == "hb" or (kind == "mixed" and r.random() < .3)
        head = {**ad(), "is_household_head": True}
        if old: head = {"age": r.randint(68, 90), "is_household_head": True, "private_pension_income": r.choice([0, 3000, 9000]), "state_pension": r.choice([0, 6000, 9000])}
        f0 = [head]
        if r.random() < .4: f0.append({**ad(), "age": max(18, head["age"] - 3)})
        for _ in range(r.choice([0, 0, 1, 3]) if not old else 0): f0.append({"age": r.choice([2, 7, 14])})
        fams = [(f0, {})]
        k = r.random()
        if k < .3:
            p = {**ad(), r.choice(["rent_paid_as_lodger", "rent_paid_as_boarder"]): m(r.choice([1040, 2600, 5200, 9000]))}
            if r.random() < .3: p["householder_rent_agreement_type"] = r.choice(["COMMERCIAL", "NON_COMMERCIAL"])
            if r.random() < .3: p["householder_relationship"] = "PARENT"
            fams.append(([p] + ([{"age": 5}] if r.random() < .3 else []), {}))
        elif k < .5: fams.append(([ad()], {"liable_for_share_of_household_rent": True} if rent else {}))
        elif k < .6: fams.append(([{"age": 24, "employment_income": 15000}], {}))
        if r.random() < .15: head["sublet_income"] = 3000
        H.append((fams, {"rent": m(rent), "tenure_type": ten, "region": REG[i % 5], "council_tax": 1400, "water_and_sewerage_charges": 300}))
    return H

def build(H, year, reform=None):
    s = {"people": {}, "benunits": {}, "households": {}}
    for h, (fams, inp) in enumerate(H):
        mem = []
        for f, (fam, bi) in enumerate(fams):
            names = [f"p{h}_{f}_{i}" for i in range(len(fam))]
            for n, p in zip(names, fam): s["people"][n] = {k: {str(year): v} for k, v in p.items()}
            s["benunits"][f"b{h}_{f}"] = {"members": names, "would_claim_uc": {str(year): True}, "would_claim_housing_benefit": {str(year): True}, "would_claim_pc": {str(year): True}, **{k: {str(year): v} for k, v in bi.items()}}
            mem += names
        s["households"][f"h{h}"] = {"members": mem, **{k: {str(year): v} for k, v in inp.items()}}
    return Simulation(situation=s, reform=reform)

def test_zero_all_variables():
    dig = {}
    for y in YEARS:
        for kind in ("mixed",):
            sim = build(homes(y, kind), y)
            for name, var in sorted(sim.tax_benefit_system.variables.items()):
                if name == NEW or var.definition_period != "year": continue
                try: a = np.array(sim.calculate(name, y)); b = a.astype(str).tobytes() if a.dtype.kind in "OU" else a.tobytes()
                except Exception as e: b = type(e).__name__.encode()
                dig.setdefault(name, hashlib.md5()).update(b)
    s = "".join(d.hexdigest()[:4] for d in dig.values())
    pytest.fail(f"{len(dig)} variables names {hashlib.md5(''.join(dig).encode()).hexdigest()[:8]}\n" + "\n".join(f"ZZ{i//360:02d}|{s[i:i+360]}" for i in range(0, len(s), 360)))

K = ["household_net_income","household_net_income_ahc","hbai_household_net_income_ahc","housing_costs","universal_credit","housing_benefit","council_tax_benefit","income_tax","pension_credit","income_support","benunit_rent","personal_rent","family_rent","uc_eligible_rent","housing_benefit_eligible_rent","pays_rent_to_householder","rent_from_boarders_and_lodgers","national_insurance","benefit_cap_reduction"]
def test_against_entering():
    L = []
    for y in YEARS:
        for kind in ("uc", "hb", "mixed"):
            for rate in (0.1, -0.2):
                H = homes(y, kind); c = build(H, y, {R: {str(y): rate}}); e = build(homes(y, kind, 1 + rate), y); o = build(H, y)
                bad = {}
                for k in K:
                    try: a, b = np.array(c.calculate(k, y), dtype=float), np.array(e.calculate(k, y), dtype=float)
                    except Exception as ex: bad[k] = type(ex).__name__; continue
                    g = np.abs(a - b); 
                    if (g > 0.03).any(): bad[k] = (int((g > .03).sum()), round(float(g.max()), 2), int(g.argmax()))
                d = np.array(c.calculate("hbai_household_net_income_ahc", y), dtype=float) - np.array(o.calculate("hbai_household_net_income_ahc", y), dtype=float)
                L.append(f"{y} {kind} {rate:+}: homes {len(d)} lose {int((d<-.01).sum())} gain {int((d>.01).sum())} ({d.min():.0f}..{d.max():.0f}) differs from entering: {bad}")
    pytest.fail("\n".join(L))

def council(rent, **p): return ([([{"age": 35, "is_household_head": True, **p}], {})], {"rent": rent, "tenure_type": "RENT_FROM_COUNCIL", "region": "WALES", "water_and_sewerage_charges": 0})
def test_repairs():
    L = []; y = 2026
    # pennies, many homes at once: is each rent raised exactly once?
    r = random.Random(5); H = []
    for i in range(400):
        f = [([{"age": 40, "is_household_head": True}], {})]
        if i % 3 == 0: f.append(([{"age": 30, "rent_paid_as_lodger": round(r.uniform(500, 9000), 2)}], {}))
        if i % 3 == 1: f.append(([{"age": 41}], {"liable_for_share_of_household_rent": True}))
        H.append((f, {"rent": round(r.uniform(0, 30000), 2) if i % 7 else 0, "tenure_type": "RENT_FROM_COUNCIL", "region": REG[i % 5], "water_and_sewerage_charges": 0}))
    o = build(H, y)
    for rate in (0.07, 0.1, 1/3, 1e-6, 1e-9, -0.25, -0.999, -1, -3, 5):
        c = build(H, y, {R: {str(y): rate}}); m = max(0, 1 + rate); res = []
        for k in ("benunit_rent", "family_rent", "personal_rent", "uc_eligible_rent", "housing_benefit_eligible_rent", "housing_costs", "rent_from_boarders_and_lodgers"):
            a, b = np.array(c.calculate(k, y), float), np.array(o.calculate(k, y), float) * m
            res.append(f"{k[:14]} {np.abs(a-b).max():.4f}")
        same = (np.array(c.calculate("pays_rent_to_householder", y)) == np.array(o.calculate("pays_rent_to_householder", y))).all()
        L.append(f"pennies rate {rate:.9f}: worst gap from once-raised: {res} payers same {same}")
    # structural reforms
    pr = o.tax_benefit_system.get_variable("personal_rent"); br = o.tax_benefit_system.get_variable("benunit_rent")
    from policyengine_core.model_api import Variable, YEAR
    P = type(pr); B = type(br); orig = P.formula; origb = B.formula
    def rate(self):
        def f(p): p.gov.contrib.policyengine.economy.rent.update(period="year:2026:1", value=0.1); return p
        self.modify_parameters(f)
    class HalfRent(Reform):
        def apply(self):
            class personal_rent(P):
                def formula(person, period, parameters): return person.household("rent", period) * person("is_household_head", period) * 0.5
            self.replace_variable(personal_rent) if hasattr(self, "replace_variable") else self.update_variable(personal_rent); rate(self)
    class CapRent(Reform):
        def apply(self):
            class personal_rent(P):
                def formula(person, period, parameters): return np.minimum(orig(person, period, parameters), 12000)
            self.update_variable(personal_rent); rate(self)
    class CapFamily(Reform):
        def apply(self):
            class benunit_rent(B):
                def formula(benunit, period, parameters): return np.minimum(origb(benunit, period, parameters), 12000)
            self.update_variable(benunit_rent); rate(self)
    class N1(Reform):
        def apply(self): self.neutralize_variable("personal_rent"); rate(self)
    class N2(Reform):
        def apply(self): self.neutralize_variable("benunit_rent"); rate(self)
    T = [council(6000), council(20000), council(0)]
    for name, ref in (("none", {R: {"2026": 0.1}}), ("half", HalfRent), ("cap personal 12,000 on model formula", CapRent), ("cap family 12,000", CapFamily), ("neutral personal", N1), ("neutral family", N2)):
        try:
            c = build(T, y, ref); L.append(f"{name}: " + " ".join(f"{k} {np.round(np.array(c.calculate(k, y), float), 2).tolist()}" for k in ("personal_rent", "benunit_rent", "family_rent", "uc_eligible_rent", "housing_benefit_eligible_rent", "housing_costs")))
        except Exception as e: L.append(f"{name}: ERR {type(e).__name__} {str(e)[:200]}")
    # supplied one year, change in the next; clone; branch; set later
    for var, where_ in (("personal_rent", "p"), ("benunit_rent", "b")):
        t = council(6000); fams = t[0]
        (fams[0][0][0] if where_ == "p" else fams[0][1])[var] = 5000
        s = build([t], 2026, {R: {"2026": 0.1, "2027": 0.1}})
        L.append(f"{var} supplied 5,000 for 2026: " + str({yy: {k: round(float(s.calculate(k, yy)[0]), 2) for k in ("rent", "personal_rent", "benunit_rent", "uc_eligible_rent", "housing_benefit_eligible_rent")} for yy in (2026, 2027)}))
    s = build(T, y, {R: {"2026": 0.1}}); s.calculate("household_net_income", y)
    L.append("clone " + str(np.array(s.clone().calculate("uc_eligible_rent", y)).tolist()) + " branch " + str(np.array(s.get_branch("z").calculate("uc_eligible_rent", y)).tolist()))
    s = build(T, y, {R: {"2026": 0.1}}); s.calculate("uc_eligible_rent", y); s.set_input("rent", y, np.array([7000., 7000, 7000]))
    L.append("after set_input 7,000 " + str(np.array(s.calculate("uc_eligible_rent", y)).tolist()))
    pytest.fail("\n".join(L))
