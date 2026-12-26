import hashlib, random
import numpy as np
import pytest
from policyengine_uk import Simulation

NAT = ["LONDON", "NORTH_WEST", "SOUTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
OUT = ["high_value_council_tax_surcharge", "household_tax", "gov_tax", "gov_balance", "household_net_income", "hbai_household_net_income", "household_benefits", "council_tax"]
S = "high_value_council_tax_surcharge"
ON = {"gov.hmrc.council_tax.high_value_surcharge.deferral.deduct_from_tax": True}


def draw(rng, y, rich=False):
    fams = []
    for f in range(rng.choice([1, 1, 1, 2])):
        g = []
        for a in range(rng.choice([1, 2])):
            p = {"age": rng.choice([30, 45, 64, 70, 82]),
                 "employment_income": rng.choice([0, 0, 12000, 17500, 35000, 35000.01, 50000, 96000]),
                 "private_pension_income": rng.choice([0, 0, 9000, 20000, 35000]),
                 "savings_interest_income": rng.choice([0, 0, 0.01, 1500]),
                 "state_pension": 0}
            if rng.random() < 0.15:
                p["self_employment_income"] = rng.choice([-5000, 8000])
            if rng.random() < 0.08:
                p["council_tax_liability_disregard_category"] = rng.choice(["SEVERELY_MENTALLY_IMPAIRED", "NOT_DISREGARDED"])
            if rng.random() < 0.08:
                p["is_severely_disabled_for_benefits"] = True
            g.append(p)
        if rng.random() < 0.3:
            g.append({"age": 8})
        fams.append(g)
    h = {"region": rng.choice(NAT[:3] if rich else NAT),
         "tenure_type": rng.choice(["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE"] + ([] if rich else ["RENT_PRIVATELY", "RENT_FROM_COUNCIL"])),
         "main_residence_value": rng.choice([2600000, 3200000, 4400000, 9000000] if rich else [0, 400000, 1990000, 2000000, 2300000, 2600000, 5600000]),
         "savings": rng.choice([0, 500, 15999.99, 16000, 16000.01, 60000]),
         "other_residential_property_value": rng.choice([0, 0, 0, 17777.77, 17777.78, 300000]),
         "council_tax": 3000}
    return fams, h


def build(homes, y, **kw):
    P, B, H = {}, {}, {}
    for i, (fams, h) in enumerate(homes):
        m = []
        for f, g in enumerate(fams):
            n = []
            for a, p in enumerate(g):
                P[f"p{i}_{f}_{a}"] = {k: {y: v} for k, v in p.items()}
                n.append(f"p{i}_{f}_{a}")
            B[f"b{i}_{f}"] = {"members": n, "would_claim_uc": {y: True}}
            m += n
        H[f"h{i}"] = {"members": m, **{k: {y: v} for k, v in h.items()}}
    return Simulation(situation={"people": P, "benunits": B, "households": H}, **kw)


def test_default():
    L = []
    for y in range(2015, 2032):
        sim = build([draw(random.Random(y * 1000 + i), y) for i in range(60)], y)
        r = [np.round(np.asarray(sim.calculate(v, y), float), 2) for v in OUT]
        L.append(f"ZH {y} " + " ".join(f"{n[:18]}:{hashlib.sha256(v.tobytes()).hexdigest()[:6]}:{v.sum():.0f}" for n, v in zip(OUT, r)))
    pytest.fail("\n".join(L), pytrace=False)


