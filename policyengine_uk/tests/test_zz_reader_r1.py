"""Throwaway reader test: made-up households only."""
import base64, zlib, hashlib, random
import numpy as np, pytest
from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
REG = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"]
PAYS = [0, 1, 4999, 5000, 5001, 8112, 9100, 12570, 24999, 25000, 25001, 50269, 50270, 50271, 60000, 150000]
C1 = "gov.hmrc.national_insurance.class_1"
V, S = "claims_veteran_employer_ni_relief", "claims_special_tax_site_employer_ni_relief"
OUT = ["ni_class_1_employer", "ni_class_1_employee", "employment_income", "employer_cost", "adjusted_employer_cost",
       "baseline_employer_cost", "salary_sacrifice_pension_ni_employer", "income_tax", "national_insurance"]
HOUT = ["household_net_income", "gov_balance"]
REFORMS = {"none": lambda y: None,
           "rate": lambda y: {f"{C1}.employer_scale[1].rate": {f"{y}-01-01.2100-12-31": 0.2}},
           "thr": lambda y: {f"{C1}.employer_scale[1].threshold": {f"{y}-01-01.2100-12-31": 300.0}, f"{C1}.thresholds.upper_secondary_threshold": {f"{y}-01-01.2100-12-31": 500.0}},
           "pen": lambda y: {"gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions": {f"{y}-01-01.2100-12-31": False}}}

def make(year, n, claims, seed=0):
    r = random.Random(seed * 1000 + year)
    s = {"people": {}, "benunits": {}, "households": {}}; info = []
    for h in range(n):
        fams = 2 if h % 7 == 0 else 1
        mem = []
        for f in range(fams):
            fam = []
            for a in range(r.choice([1, 2])):
                p = f"p{h}_{f}_{a}"
                pay = r.choice(PAYS + [r.randrange(1, 90000)] * 6)
                q = dict(age=r.choice([15, 16, 18, 20, 21, 23, 24, 25, 35, 50, 66, 70]), is_apprentice=r.random() < .3, employment_income=pay,
                         self_employment_income=r.choice([0, 0, 0, -3000, 9000]), employer_pension_contributions=r.choice([0, 0, 2000]),
                         statutory_sick_pay=r.choice([0, 0, 0, 1500]),
                         pension_contributions_via_salary_sacrifice=r.choice([0, 0, 0, 6000]) if pay > 20000 else 0)
                c = r.choice(["", "", "V", "S", "VS"])
                if claims:
                    if "V" in c: q[V] = True
                    if "S" in c: q[S] = True
                    if h % 5 == 0 and c == "": q[V] = False; q[S] = False
                s["people"][p] = {k: {year: v} for k, v in q.items()}
                fam.append(p); info.append((h, c if claims else "", q))
            if r.random() < .4:
                p = f"c{h}_{f}"; s["people"][p] = {"age": {year: r.choice([0, 3, 9, 14])}}; fam.append(p); info.append((h, "", {"age": 5}))
            s["benunits"][f"b{h}_{f}"] = {"members": fam}; mem += fam
        s["households"][f"h{h}"] = {"members": mem, "region": {year: REG[h % 5]}}
    return s, info

def hashes(sim, year, n):
    vals = [np.asarray(sim.calculate(v, year), float) for v in OUT]
    hh = [np.asarray(sim.calculate(v, year), float) for v in HOUT]
    hid = np.asarray(sim.populations["household"].members_entity_id)
    out = b""
    for h in range(n):
        d = [np.round(v[hid == h], 3).tolist() for v in vals] + [float(round(v[h], 2)) for v in hh]
        out += hashlib.sha1(repr(d).encode()).digest()[:2]
    return out

def test_noclaim_hash():
    out = {}
    N = 120
    for y in range(2015, 2039, 1):
        for name, f in REFORMS.items():
            if name != "none" and y % 3 != 2: continue
            s, _ = make(y, N, False)
            out[f"{y}{name}"] = hashes(Simulation(situation=s, reform=f(y)), y, N)
    lines = [f"@{k} {hashlib.sha1(v).hexdigest()[:12]}" for k, v in out.items()]
    pytest.fail("HASHES " + " ".join(lines[:30]) + "\n" + " ".join(lines[30:]), pytrace=False)

def lawlimit(y, q, c, uel):
    lim = 0
    if "V" in c and 2021 <= y <= 2027: lim = 50270
    if "S" in c and 2022 <= y <= 2037: lim = max(lim, 25000)
    return lim

def test_claims_against_law():
    from policyengine_uk import CountryTaxBenefitSystem
    tbs = CountryTaxBenefitSystem()
    if V not in tbs.variables: pytest.skip("main")
    msgs = []; stats = {}
    N = 150
    for y in list(range(2015, 2031)) + [2034, 2037, 2038]:
        for name, f in REFORMS.items():
            if name != "none" and y not in (2021, 2022, 2025, 2027, 2029): continue
            ref = f(y)
            s, info = make(y, N, True, 1); s0, _ = make(y, N, False, 1)
            sim, sim0 = Simulation(situation=s, reform=ref), Simulation(situation=s0, reform=ref)
            g = lambda z, v: np.asarray(z.calculate(v, y), float)
            p = sim.tax_benefit_system.parameters(f"{y}-04-30").gov.hmrc.national_insurance.class_1
            r = float(p.employer_scale.rates[1]); t = float(p.employer_scale.thresholds[1]) * 52
            pb = tbs.parameters(f"{y}-04-30").gov.hmrc.national_insurance.class_1
            e, e0 = g(sim, "ni_class_1_employer"), g(sim0, "ni_class_1_employer")
            base = g(sim, "ni_class_1_income") + (g(sim, "employer_pension_contributions") if name == "pen" else 0)
            t0 = g(sim0, "ni_class_1_employer_threshold"); t1 = g(sim, "ni_class_1_employer_threshold")
            ec, ac, bc = (g(sim, v) for v in ("employer_cost", "adjusted_employer_cost", "baseline_employer_cost"))
            pay, pay0 = g(sim, "employment_income"), g(sim0, "employment_income")
            cons = {v: (g(sim, v), g(sim0, v)) for v in ("ni_class_1_employee", "income_tax")}
            n = [0, 0, 0, 0]
            for i, (h, c, q) in enumerate(info):
                if q.get("age") == 5: continue
                lim = max(t0[i], lawlimit(y, q, c, 0)); n[0] += 1
                exp = r * max(base[i] - lim, 0) if q["age"] >= 17 else None
                if exp is not None and abs(e[i] - exp) > .02: msgs.append((y, name, c, q, "ERNI", e[i], exp))
                if e[i] < e0[i] - .01: n[1] += 1
                if e[i] > e0[i] + .01: n[2] += 1
                if q["age"] == 15 and e[i] != 0: msgs.append((y, name, "under16", e[i]))
                if q["age"] >= 17 and abs(ec[i] - ac[i]) > .03: msgs.append((y, name, c, q, "COST", ec[i], ac[i]))
                if q["age"] >= 17 and ref and pay[i] > 1 and abs(bc[i] - ac[i]) > .03 : msgs.append((y, name, c, q, "FIXED", bc[i], ac[i])) 
                if not c and (t1[i] != t0[i] or e[i] != e0[i] or pay[i] != pay0[i]): msgs.append((y, name, "NOCLAIM", q, e[i], e0[i]))
                if not ref and any(abs(a[i] - b[i]) > .001 for a, b in cons.values()): msgs.append((y, name, c, q, "EMPLOYEE"))
                if ref and lim - t0[i] > 0 and c and base[i] < lim: n[3] += abs(pay[i] - q["employment_income"]) < .01
            stats[f"{y}{name}"] = n
    # reported marginal rates keep the claim
    def one(**k):
        return Simulation(situation={"people": {"a": {"age": {2025: 35}, "employment_income": {2025: 30000}, **{x: {2025: v} for x, v in k.items()}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}})
    mt = [(list(k), [float(one(**k).calculate(v, 2025)[0]) for v in ("marginal_tax_rate", "marginal_tax_rate_wrt_employer_cost")]) for k in ({}, {V: True}, {S: True})]
    z = one(**{V: True}); mt.append(("baseline/clone", float(z.clone().calculate("ni_class_1_employer", 2025)[0]), float(z.calculate("gov_tax", 2025)[0]), float(one().calculate("gov_tax", 2025)[0])))
    pytest.fail("STATS n,less,more,payheld " + str(stats)[:2600] .replace("'20", "\n'20", 0)+ f"\nMTR {mt}\nBAD {len(msgs)}\n" + "\n".join(str(m)[:380] for m in msgs[:25]), pytrace=False)
