import hashlib, random
import numpy as np, pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation
R = "gov.contrib.policyengine.economy.rent"
REG = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_WEST"]
YEARS = [2022, 2026]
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
        if r.random() < .4: head["property_income"] = r.choice([-2500, 1800])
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

