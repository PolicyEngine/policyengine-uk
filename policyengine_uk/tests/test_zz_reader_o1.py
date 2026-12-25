import hashlib, random
from fractions import Fraction as F
from math import ceil, floor
import numpy as np, pytest
from policyengine_uk import Simulation
try:
    from policyengine_uk.utils import carers_class_1 as cc
except ImportError:
    cc = None
NAT = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
LIM = {2015:110,2016:110,2017:116,2018:120,2019:123,2020:128,2021:128,2022:132,2023:139,2024:151,2025:196,2026:204,2027:204,2028:204,2030:204}
KEYS = ["carers_allowance_earnings","carers_allowance","carer_support_payment","ni_class_1_employee","national_insurance","universal_credit","household_net_income"]
out = []

def sit(homes, year):
    s = {"people": {}, "benunits": {}, "households": {}}
    for h, (nation, fams) in enumerate(homes):
        mem = []
        for f, fam in enumerate(fams):
            names = [f"p{h}_{f}_{i}" for i in range(len(fam))]
            for n, p in zip(names, fam):
                s["people"][n] = {k: {str(year): v} for k, v in p.items()}
            s["benunits"][f"b{h}_{f}"] = {"members": names}
            mem += names
        s["households"][f"h{h}"] = {"members": mem, "country": {str(year): nation}}
    return s

def worker(r, year):
    lim = LIM[year]
    pay = round(r.uniform(0.8, 3.2) * lim * 52, 2)
    net = pay - 0.2 * max(0, pay - 12570) - 0.1 * max(0, pay - 11000)
    pen = max(0, round(2 * (net - 52 * (lim + r.uniform(-4, 4))), 2))
    p = {"age": r.choice([24, 40, 55, 63]), "care_hours": r.choice([0, 36, 40, 50]), "employment_income": pay}
    p[r.choice(["employee_pension_contributions", "personal_pension_contributions"])] = min(pen, pay)
    return p

def homes(year):
    r = random.Random(9000 + year); H = []
    for i in range(170):
        n = NAT[i % 4]; k = i % 10; w = worker(r, year)
        if k in (0, 1, 2): fams = [[w]]
        elif k == 3: fams = [[w, worker(r, year)]]
        elif k == 4: fams = [[w, {"age": 41}], [worker(r, year), {"age": 7}]]
        elif k == 5: w["employment_income"] = r.choice([0, -500, 0.01, 60000, 95000.55]); fams = [[w]]
        elif k == 6: w["self_employment_income"] = round(r.uniform(-3000, 14000), 2); fams = [[w, {"age": 3}]]
        elif k == 7: w["is_full_year_category_a_director"] = True; fams = [[w]]
        elif k == 8: w["age"] = r.choice([15, 16, 17, 65, 66, 67, 70]); fams = [[w, {"age": 38, "is_disabled_for_benefits": True}]]
        else: w["statutory_sick_pay"] = round(r.uniform(0, 2500), 2); w["carers_allowance_care_charges"] = round(r.uniform(0, 1500), 2); fams = [[w]]
        H.append((n, fams))
    return H

def patched(on):
    """main's deduction, on the branch"""
    if cc is None: return
    sim = Simulation(situation=sit([("ENGLAND", [[{"age": 40}]])], 2025))
    from policyengine_uk.utils.capital_valuation import exact_amount
    return exact_amount

def run(year, H, reform=None, main_way=False, keys=KEYS, allv=False):
    sim = Simulation(situation=sit(H, year), reform=reform)
    if main_way and cc is not None:
        from policyengine_uk.utils.capital_valuation import exact_amount
        v = sim.tax_benefit_system.get_variable("carers_allowance_earnings")
        for f in v.formulas.values():
            f.__globals__["carers_class_1"] = lambda person, period, parameters: exact_amount(person("ni_class_1_employee", period))
    d = {k: np.array(sim.calculate(k, year), dtype=float) for k in keys}
    if allv:
        for name, var in sim.tax_benefit_system.variables.items():
            if var.definition_period == "year" and name not in d:
                try: a = np.array(sim.calculate(name, year))
                except Exception: continue
                d[name] = a
    if main_way and cc is not None:
        for f in v.formulas.values(): f.__globals__["carers_class_1"] = cc.carers_class_1
    return d

def h(a): return hashlib.md5(np.round(a, 2).tobytes()).hexdigest()[:6]
PT = {2015:672,2016:672,2017:680,2018:702,2019:719,2020:792,2021:797,2023:1048,2024:1048,2025:1048,2026:1048}
UEL = {2015:3532,2016:3583,2017:3750,2018:3863,2019:4167,2020:4167}
def hand_ni(pay, year):
    m = F(str(pay)) / 12; tot = F(0)
    for i in range(12):   # April = 0
        if year == 2022: pt = 823 if i < 3 else 1048
        else: pt = PT[year]
        if year == 2022: main, add = (F("0.1325"), F("0.0325")) if i < 7 else (F("0.12"), F("0.02"))
        elif year == 2023: main, add = (F("0.12") if i < 9 else F("0.10")), F("0.02")
        else: main, add = (F("0.12") if year < 2023 else F("0.08")), F("0.02")
        u = UEL.get(year, 4189)
        c = main * max(0, min(m, u) - pt) + add * max(0, m - u)
        p = c * 100; tot += F(ceil(p - F(1, 2)), 100)
    return tot
PA = {2015:10600,2016:11000,2017:11500,2018:11850,2019:12500,2020:12500}

def table():
    for year in [2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025,2026,2027,2028,2030]:
        H = homes(year); people = [(n, k, p) for k, (n, fams) in enumerate(H) for fam in fams for p in fam]
        allv = year in (2016, 2022, 2025, 2027)
        old = run(year, H, main_way=True, allv=allv)
        out.append(f"{year} mainway " + " ".join(h(old[k]) for k in KEYS))
        if cc is None: continue
        new = run(year, H, allv=allv)
        d = new["carers_allowance_earnings"] - old["carers_allowance_earnings"]
        aw = lambda x: x["carers_allowance"] + x["carer_support_payment"]
        da = aw(new) - aw(old)
        moved = [k for k in new if new[k].dtype.kind in "fiub" and not np.allclose(new[k].astype(float), old[k].astype(float), atol=0.01, equal_nan=True)]
        # hand check: age 24-63 employees without other pay, not directors in 2022
        chk = bad = 0; worst = 0
        if year <= 2026:
            for i, (n, k, p) in enumerate(people):
                if k % 10 in (6, 8, 9) or "employment_income" not in p or p["employment_income"] < 0: continue
                if year == 2022 and p.get("is_full_year_category_a_director"): continue
                pay = p["employment_income"]; ni = float(hand_ni(pay, year))
                tax_plus = pay - 0.5 * (p.get("employee_pension_contributions", 0) + p.get("personal_pension_contributions", 0))
                # tax from main's own earnings: old = tax_plus - tax - old ni
                exp = old["carers_allowance_earnings"][i] + old["ni_class_1_employee"][i] - ni
                if old["carers_allowance_earnings"][i] <= 0: continue
                chk += 1; g = abs(max(0, exp) - new["carers_allowance_earnings"][i]); worst = max(worst, g); bad += g > 0.006
        out.append(f"{year} people {len(d)} earnings moved {int((abs(d)>0.004).sum())} range {d.min():.2f}..{d.max():.2f}; awards lost {int((da<-1).sum())} gained {int((da>1).sum())}; hand {chk} bad {bad} worst {worst:.4f}; vars moved {len(moved)}: {moved[:14]}")
        for i in np.where(abs(da) > 1)[0][:3]:
            n, k, p = people[i]; out.append(f"   {n} kind {k%10} {p} earn {old['carers_allowance_earnings'][i]/52:.4f}->{new['carers_allowance_earnings'][i]/52:.4f} NI {old['ni_class_1_employee'][i]:.2f}")

S = "gov.hmrc.national_insurance.class_1."
REF = {
 "none": None,
 "PA 15000": {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2025": 15000, "2022": 15000}},
 "UC taper": {"gov.dwp.universal_credit.means_test.reduction_rate": {"2025": 0.4, "2022": 0.4}},
 "employer NI": {S+"employer_scale[1].rate": {"2025": 0.2, "2022": 0.2}},
 "same rate": {S+"employee_scale[1].rate": {"2025": 0.08}},
 "legacy main .2": {S+"rates.employee.main": {"2025": 0.2, "2022": 0.2}},
 "main .0801": {S+"employee_scale[1].rate": {"2025": 0.0801}},
 "additional .05": {S+"employee_scale[2].rate": {"2025": 0.05, "2022": 0.05}},
 "UEL 500": {S+"employee_scale[2].threshold": {"2025": 500, "2022": 500}},
 "PT 100": {S+"thresholds.primary_threshold": {"2025": 100, "2022": 100}},
 "from Oct": {S+"employee_scale[1].rate": {"2025-10-01.2100-12-31": 0.2}},
 "CA limit": {"gov.dwp.carers_allowance.earnings_limit": {"2025": 250, "2022": 250}},
}
def test_reforms():
    lines = []
    ref_h = [("ENGLAND", [[{"age": 45, "care_hours": 40, "employment_income": 20000, "employee_pension_contributions": 4000}]]),
             ("SCOTLAND", [[{"age": 45, "care_hours": 40, "employment_income": 60000, "employee_pension_contributions": 48000}]]),
             ("WALES", [[{"age": 45, "care_hours": 40, "employment_income": 14100, "personal_pension_contributions": 5000}, {"age": 44, "employment_income": 30000}]])]
    for y in (2025, 2022):
        for name, r in REF.items():
            try:
                a = run(y, ref_h, r, main_way=True); b = run(y, ref_h, r)
                lines.append(f"{y} {name:16} mainway {np.round(a['carers_allowance_earnings'],2).tolist()} NI {np.round(a['ni_class_1_employee'],2).tolist()} | here {np.round(b['carers_allowance_earnings'],2).tolist()} aw {np.round(b['carers_allowance']+b['carer_support_payment'],2).tolist()} was {np.round(a['carers_allowance']+a['carer_support_payment'],2).tolist()}")
            except Exception as e: lines.append(f"{y} {name} ERR {type(e).__name__} {str(e)[:150]}")
    # branch, clone, order of calculation, later year read, set_input afterwards
    try:
        s = Simulation(situation=sit(ref_h, 2025)); s.calculate("ni_class_1_employee", 2025); s.calculate("household_net_income", 2025)
        c = s.clone(); b = s.get_branch("x"); b2 = Simulation(situation=sit(ref_h, 2025))
        lines.append("order/clone/branch " + str([np.round(x.calculate("carers_allowance_earnings", 2025), 2).tolist() for x in (s, c, b)]))
        b2.calculate("carers_allowance_earnings", 2025); lines.append("2026 after 2025 " + str(np.round(b2.calculate("carers_allowance_earnings", 2026), 2).tolist()))
        lines.append("NI after = " + str(np.round(b2.calculate("ni_class_1_employee", 2025), 2).tolist()))
        c2 = Simulation(situation=sit(ref_h, 2025)); c2.set_input("employment_income", 2025, np.array([14000., 14000, 14000, 0])); lines.append("set_input pay " + str(np.round(c2.calculate("carers_allowance_earnings", 2025), 2).tolist()))
    except Exception as e: lines.append(f"ERR {type(e).__name__} {str(e)[:200]}")
    pytest.fail("\n".join(lines))
def test_table_print():
    table(); pytest.fail("\n".join(out))
