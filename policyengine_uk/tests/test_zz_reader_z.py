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


def hand(home):
    fams, h = home
    people = [p for g in fams for p in g]
    inc = 0
    for p in people:
        t = round(100 * (p.get("employment_income", 0) + p.get("private_pension_income", 0) + p.get("savings_interest_income", 0)))
        t += 100 * max(p.get("self_employment_income", 0), 0)
        inc += t
    cap = round(100 * h["savings"]) + round(90 * h["other_residential_property_value"])
    dis = False
    for p in people:
        c = p.get("council_tax_liability_disregard_category", "?")
        dis |= c == "SEVERELY_MENTALLY_IMPAIRED" or (c == "?" and p.get("is_severely_disabled_for_benefits", False))
    return inc <= 3500000 or cap <= 1600000 or dis


def test_hand():
    L = []
    for y in (2028, 2029, 2030):
        homes = [draw(random.Random(y * 7000 + i), y, True) for i in range(150)]
        # Everyone's facts are entered, so that no default stands in for one.
        for fams, h in homes:
            for g in fams:
                for p in g:
                    p.setdefault("is_severely_disabled_for_benefits", False)
        off, on = build(homes, y), build(homes, y, reform=ON)
        d = off.calculate(S + "_deferred", y); o = off.calculate(S + "_liability", y); s = off.calculate(S, y); t = on.calculate(S, y)
        want = np.array([hand(h) for h in homes])
        bad = [i for i in range(len(homes)) if o[i] > 0 and (d[i] > 0) != want[i]]
        n0, n1 = off.calculate("household_net_income", y), on.calculate("household_net_income", y)
        L.append(f"ZR {y}: owe {(o > 0).sum()} defer {(d > 0).sum()} not as by hand {len(bad)}; surcharge = owed {bool((s == o).all())}; with switch surcharge = owed - deferred {float(abs(t - (o - d)).max()):.3f}; net rises by deferred, worst gap {float(abs(n1 - n0 - d).max()):.4f}; lowest change {float((n1 - n0).min()):.4f}")
        for i in bad[:6]:
            f, h = homes[i]
            L.append(f"ZB {y} {[{k[:12]: v for k, v in p.items() if v} for g in f for p in g]} sav {h['savings']} prop {h['other_residential_property_value']} by hand {want[i]} model {d[i]}"[:390])
    pytest.fail("\n".join(L), pytrace=False)


def home(people, h, second=None, reform=None, y=2028):
    base = {"region": "LONDON", "tenure_type": "OWNED_OUTRIGHT", "main_residence_value": 9000000, "council_tax": 0}
    homes = [([people], {**base, **h})]
    if second:
        homes.append(([second[0]], {**base, "main_residence_value": 300000, **second[1]}))
    return build(homes, y, **({"reform": reform} if reform else {}))


def test_limits():
    L = []
    def show(tag, sim):
        g = lambda v: [round(float(x), 2) for x in sim.calculate(v, 2028)]
        L.append(f"ZL {tag}: owed {g(S + '_liability')} deferred {g(S + '_deferred')} surcharge {g(S)}")
    e35 = [{"age": 45, "employment_income": 35000}]; r = [{"age": 45, "employment_income": 96000}]
    show("35,000 earner, 60,000 saved", home(e35, {"savings": 60000}, (r, {})))
    show("  eligibility entered for another home", home(e35, {"savings": 60000}, (r, {S + "_deferral_eligible": False})))
    show("96,000 earner, 60,000 saved", home(r, {"savings": 60000}, (r, {})))
    sev = [{**r[0], "pip_dl_category": "ENHANCED"}]
    show("96,000 earner on PIP, 60,000 saved", home(sev, {"savings": 60000}, (r, {})))
    show("  disability false entered for another home", home(sev, {"savings": 60000}, ([{**r[0], "is_severely_disabled_for_benefits": False}], {})))
    show("  total_income entered for another home", home(r, {"savings": 60000}, ([{"age": 45, "total_income": 50000}], {})))
    show("retired owner of the description", home([{"age": 68, "private_pension_income": 29000, "savings_interest_income": 1000, "state_pension": 0}], {"savings": 60000, "main_residence_value": 2300000}))
    show("  with the switch", home([{"age": 68, "private_pension_income": 29000, "savings_interest_income": 1000, "state_pension": 0}], {"savings": 60000, "main_residence_value": 2300000}, reform=ON))
    for tr, cw, sv in ((9900.00, 9899.99, 6100.01), (10000.03, 10000.02, 5999.98), (10000.03, 10000.03, 5999.98), (9900, 9900, 6100.01), (9900, 9900, 6100.0)):
        show(f"trusts {tr} wealth {cw} savings {sv}", home([{"age": 45, "employment_income": 96000.01}], {"savings": sv, "unit_and_investment_trusts": tr, "corporate_wealth": cw}))
    obr = {"gov.hmrc.council_tax.high_value_surcharge.deferral." + k: v for k, v in {"income.limit": 29999.99, "income.sources": ["hbai_household_net_income"], "require_both_tests": True, "capital.limit": 1e12, "disability_route": False, "take_up": 0.75, "deduct_from_tax": True}.items()}
    try:
        show("OBR setting", home([{"age": 45, "employment_income": 80000.16, "private_pension_income": 10000.01, "employee_pension_contributions": 40000.17, "income_tax": 15000, "national_insurance": 5000}], {"savings": 60000, "main_residence_value": 2300000}, reform=obr))
    except Exception as x:
        L.append(f"ZL OBR {type(x).__name__} {str(x)[:300]}")
    pytest.fail("\n".join(L), pytrace=False)
