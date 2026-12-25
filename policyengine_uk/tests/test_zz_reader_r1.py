"""Throwaway reader test: made-up households only."""
import hashlib, random
import numpy as np, pytest
from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
REG = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"]
M = "is_in_contracted_out_pension_scheme"; C1 = "gov.hmrc.national_insurance.class_1"
PAYS = [0, 1, 5823, 5824, 5831, 5832, 5833, 8059, 8060, 8061, 8112, 8420, 30000, 40040, 40043, 40044, 40045, 42380, 42385, 60000, 150000]
OUT = ["ni_class_1_employer", "ni_class_1_employee", "ni_class_4", "ni_class_2", "national_insurance", "income_tax", "employment_income", "employer_cost", "adjusted_employer_cost", "carers_allowance", "esa_exempt_work_earnings"]
N = 160

def make(year, member, seed=3):
    r = random.Random(seed * 1000 + year); s = {"people": {}, "benunits": {}, "households": {}}; info = []
    for h in range(N):
        mem = []
        for f in range(2 if h % 7 == 0 else 1):
            fam = []; cl = r.random() < .5
            for a in range(r.choice([1, 2])):
                p = f"p{h}_{f}_{a}"; pay = r.choice(PAYS + [r.randrange(1, 70000)] * 8)
                q = dict(age=r.choice([15, 15, 16, 18, 20, 21, 24, 35, 50, 62, 64, 65, 70]), is_apprentice=r.random() < .2, employment_income=pay,
                         months_since_last_birthday=r.randrange(0, 12), gender=r.choice(["MALE", "FEMALE"]), is_full_year_category_a_director=r.random() < .15,
                         self_employment_income=r.choice([0, 0, 0, -3000, 9000, 45000]), statutory_sick_pay=r.choice([0, 0, 0, 1500]), statutory_maternity_pay=0)
                m = r.random() < .75
                if member and m: q[M] = True
                s["people"][p] = {k: {year: v} for k, v in q.items()}; fam.append(p); info.append((h, m, q))
            if r.random() < .5:
                p = f"c{h}_{f}"; s["people"][p] = {"age": {year: r.choice([0, 3, 9])}}; fam.append(p); info.append((h, False, None))
            s["benunits"][f"b{h}_{f}"] = {"members": fam, "claims_all_entitled_benefits": {year: True}, "would_claim_uc": {year: cl}}; mem += fam
        s["households"][f"h{h}"] = {"members": mem, "region": {year: REG[h % 5]}, "rent": {year: 6000}, "tenure_type": {year: "RENT_FROM_COUNCIL"}}
    return s, info

def g(sim, v, y): return np.asarray(sim.calculate(v, y), float)

def digest(sim, y): return hashlib.sha1(b"".join(np.round(g(sim, v, y), 3).tobytes() for v in OUT + ["household_net_income", "gov_balance"])).hexdigest()[:10]

def rate(y): return {f"{C1}.employer_scale[1].rate": {f"{y}-01-01.2100-12-31": 0.2}}

def test_hash_not_members():
    out = [f"{y}{'r' if ref else ''}:" + digest(Simulation(situation=make(y, False)[0], reform=ref), y) for y in (2015, 2016, 2019, 2022, 2025, 2029) for ref in (None, rate(y))]
    pytest.fail("HASHES " + " ".join(out[:6]) + "\n" + " ".join(out[6:]), pytrace=False)

def has(): 
    from policyengine_uk import CountryTaxBenefitSystem
    return M in CountryTaxBenefitSystem().variables

def test_members_against_hmrc_table():
    if not has(): pytest.skip("main")
    out = []; bad = []; ex = []
    for y in (2016, 2020, 2026):
        out.append(f"{y} same as not member: {digest(Simulation(situation=make(y, True)[0]), y) == digest(Simulation(situation=make(y, False)[0]), y)}")
    y = 2015; tot = [0] * 8; mx = [0, 0]
    for seed in range(1, 6):
        s, info = make(y, True, seed); a = Simulation(situation=s); b = Simulation(situation=make(y, False, seed)[0])
        ee, er, ee0, er0 = g(a, "ni_class_1_employee", y), g(a, "ni_class_1_employer", y), g(b, "ni_class_1_employee", y), g(b, "ni_class_1_employer", y)
        inc = g(a, "ni_class_1_income", y); c4 = g(a, "ni_class_4", y) - g(b, "ni_class_4", y); liab = sum(g(a, "ni_class_1_primary_liable", f"{y}-{k:02d}") for k in range(1, 13))
        ec, ac = g(a, "employer_cost", y), g(a, "adjusted_employer_cost", y); hn = g(a, "household_net_income", y) - g(b, "household_net_income", y); gb = g(a, "gov_balance", y) - g(b, "gov_balance", y)
        tax = g(a, "income_tax", y) - g(b, "income_tax", y)
        for i, (h, m, q) in enumerate(info):
            if q is None: continue
            if not m:
                if ee[i] != ee0[i] or er[i] != er0[i]: bad.append(("NONMEMBER", q))
                continue
            tot[0] += 1; k = liab[i]; pay = inc[i]
            lo, hi = (5824, 40040) if q["is_full_year_category_a_director"] else (5832, 40044)
            band = max(min(pay, hi) - lo, 0) / 12; main = .12 * max(min(pay, 42380) - 8060, 0) / 12; add = .02 * max(pay - 42380, 0) / 12
            want = k * (max(main - .014 * band, 0) + add); wanter = er0[i] - k * (.034 * band + max(.014 * band - main, 0))
            if abs(want - ee[i]) > .02 or abs(wanter - er[i]) > .02: bad.append((round(want, 2), ee[i], round(wanter, 2), er[i], k, q))
            tot[1] += ee[i] < ee0[i] - .005; tot[2] += ee[i] > ee0[i] + .005; tot[3] += er[i] < er0[i] - .005; tot[4] += er[i] > er0[i] + .005; tot[5] += er[i] < -.005; tot[6] += abs(c4[i]) > .005; tot[7] += abs(ec[i] - ac[i]) > .05
            mx = [max(mx[0], ee0[i] - ee[i]), max(mx[1], er0[i] - er[i])]
            if abs(c4[i]) > .005 or abs(tax[i]) > .005: ex.append(("C4/tax", c4[i], tax[i], q))
        for h in range(N):
            if hn[h] < -.02: ex.append(("NETDOWN", round(hn[h], 2), [q for hh, m, q in info if hh == h]))
        out.append(f"seed {seed}: net up {int((hn > .02).sum())} down {int((hn < -.02).sum())}")
    pytest.fail("MEMBERS " + "; ".join(out) + f"\nn,ee less,ee more,er less,er more,er negative,class4 changed,cost mismatch {tot} max saving {mx}\nBAD {len(bad)}\n" + "\n".join(str(b)[:380] for b in bad[:12]) + f"\nEX {len(ex)}\n" + "\n".join(str(b)[:395] for b in ex[:10]), pytrace=False)

def test_reform_cost():
    if not has(): pytest.skip("main")
    out = []
    for age in (19, 40):
        for pay in (10000, 30000, 45000):
            for r in (None, rate(2015)):
                for mem in (False, True):
                    s = {"people": {"a": {"age": {2015: age}, "employment_income": {2015: pay}, M: {2015: mem}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}}
                    z = Simulation(situation=s, reform=r); v = [round(float(z.calculate(n, 2015)[0]), 2) for n in ("employment_income", "ni_class_1_employer", "employer_cost", "adjusted_employer_cost", "baseline_employer_cost")]
                    if r: v.append(round(float(z.baseline.calculate("employer_cost", 2015)[0]), 2))
                    out.append(f"{age} {pay} {'20%' if r else 'law'} member={mem}: {v}")
    pytest.fail("COST pay, ERNI, employer_cost, adjusted, baseline, baseline sim cost\n" + "\n".join(out), pytrace=False)
