"""Throwaway comparison of two commits over drawn households."""
import collections, json, os, random, subprocess, sys, tempfile
MAIN = "3e1d734e204a40e327b9eda004c1a53c8058f0fa"
NATIONS = [("NORTH_WEST", "MAIDSTONE"), ("WALES", "CARDIFF"), ("SCOTLAND", "GLASGOW_CITY"), ("NORTHERN_IRELAND", None),
           ("LONDON", "MERTON"), ("LONDON", "KINGSTON_UPON_THAMES"), ("LONDON", "NEWHAM"), ("LONDON", "WESTMINSTER"), ("SOUTH_EAST", "OXFORD")]
OUT = ["household_net_income", "universal_credit", "housing_benefit", "income_support", "council_tax_benefit", "simulated_council_tax_reduction_benunit",
       "pension_credit", "savings_credit", "guarantee_credit", "tax_free_childcare", "child_tax_credit", "working_tax_credit", "esa_income", "jsa_income", "maintenance_loan", "winter_heating_payment",
       "warm_home_discount", "tv_licence", "benefit_cap_reduction", "child_benefit", "income_tax", "national_insurance", "free_school_meals",
       "winter_fuel_payment", "disability_premium", "housing_benefit_applicable_income_childcare_element", "extended_childcare_entitlement", "housing_benefit_applicable_income", "pension_credit_income", "income_support_applicable_income", "council_tax_reduction_tax_deduction", "housing_benefit_assessable_capital"]
P0 = dict(age=40, employment_income=0, self_employment_income=0, weekly_hours=0, private_pension_income=0, state_pension=0, dla_sc_category="NONE", dla_m_category="NONE",
          pip_dl_category="NONE", pip_m_category="NONE", attendance_allowance=0, armed_forces_independence_payment=0, incapacity_benefit_reported=0, sda_reported=0,
          esa_contrib_reported=0, is_blind=False, is_disabled_for_benefits=False, uc_limited_capability_for_work=False, receives_limited_capability_for_work_credits=False,
          childcare_expenses=0, housing_benefit_reported=0, income_support_reported=0, current_education="NOT_IN_EDUCATION", ni_class_3=0, employment_income_tax_paid=-1,
          spousal_maintenance_income=0, savings_interest_income=0, employee_pension_contributions=0)
B0 = dict(would_claim_uc=False, benunit_reported_capital=-1)
def cat(r, p, *c): return r.choice(c) if r.random() < p else "NONE"
def award(r, m, kid):
    a = m["age"]
    if r.random() > (0.6 if kid else 0.5): return
    k = r.choice(["dla", "pip"] if not kid or a > 15 else ["dla"]) if a < 66 else "aa"
    if not kid: k = r.choice([k, k, "ib", "sda", "afip", "blind", "flag"]) if a < 66 else "aa"
    if k == "dla": m["dla_sc_category"] = cat(r, .7, "LOWER", "MIDDLE", "HIGHER"); m["dla_m_category"] = cat(r, .6, "LOWER", "HIGHER")
    if k == "pip": m["pip_dl_category"] = cat(r, .7, "STANDARD", "ENHANCED"); m["pip_m_category"] = cat(r, .6, "STANDARD", "ENHANCED")
    if k == "aa": m["attendance_allowance"] = 3000
    if k == "ib": m["incapacity_benefit_reported"] = r.choice([3000, 5000])
    if k == "sda": m["sda_reported"] = 4000
    if k == "afip": m["armed_forces_independence_payment"] = 7000
    if k == "blind": m["is_blind"] = True
    if k == "flag": m["is_disabled_for_benefits"] = True
def home(r, kind):
    reg, la = r.choice(NATIONS)
    fams = []
    claimtype = r.choice(["uc", "hb", "hb", "is"])
    for b in range(2 if r.random() < .25 else 1):
        old = r.random() < (.6 if kind == "ni3" else .12)
        adults = [dict(P0, age=r.randint(66, 88) if old else r.randint(19, 64)) for _ in range(r.choice([1, 1, 2]))]
        kids = [] if old else [dict(P0, age=r.choice([1, 4, 8, 11, 13, 15, 16, 16, 17])) for _ in range(r.choice([0, 1, 2, 3]))]
        for i, a in enumerate(adults):
            if a["age"] >= 66:
                a["state_pension"] = r.choice([0, 7000, 9000, 11000, 12000]); a["private_pension_income"] = r.choice([0, 1000, 2500, 5000])
            if r.random() < (.2 if a["age"] >= 66 else .6):
                a["weekly_hours"] = r.choice([8, 15, 16, 24, 30, 38]); w = a["weekly_hours"] * 52 * r.choice([10, 13, 20])
                if r.random() < .8: a["employment_income"] = w
                else: a["self_employment_income"] = r.choice([w, 0, -2000])
            if kind == "aw":
                award(r, a, False)
                if r.random() < .15: a["esa_contrib_reported"] = 4500
                if r.random() < .07: a["uc_limited_capability_for_work"] = True
            if r.random() < .08 and a["age"] < 40: a["current_education"] = "TERTIARY"
            if kind == "ni3":
                if r.random() < .7: a["ni_class_3"] = r.choice([100, 174.5, 733.2, 907.4, 957.8])
                if a["employment_income"] and r.random() < .5: a["employment_income_tax_paid"] = r.choice([0, 200, .1 * a["employment_income"], .2 * a["employment_income"]])
                if r.random() < .1: a["spousal_maintenance_income"] = 1200
                if r.random() < .2: a["employee_pension_contributions"] = r.choice([300, 1000])
                if r.random() < .15: a["savings_interest_income"] = r.choice([100, 700])
        for k in kids:
            if k["age"] >= 16: k["current_education"] = "UPPER_SECONDARY"
            if kind == "aw": award(r, k, True)
            if r.random() < .6: k["childcare_expenses"] = r.choice([2000, 5200, 9100, 15600])
        if claimtype == "uc": bu = dict(would_claim_uc=True)
        else:
            bu = dict(would_claim_uc=False); adults[0]["housing_benefit_reported"] = 1
            if claimtype == "is" and not old: adults[0]["income_support_reported"] = 1
        bu["benunit_reported_capital"] = -1
        if kind == "ni3" and r.random() < .5: bu["benunit_reported_capital"] = r.choice([0, 6000, 11000, 16000, 16001, 20000])
        fams.append((adults + kids, bu))
    hh = dict(region=reg, rent=r.choice([0, 5200, 7800, 12000]), council_tax=r.choice([1200, 1800, 2600]), savings=r.choice([0, 0, 0, 5999, 6000, 11000, 16000, 16001, 20000]), tenure_type="RENT_FROM_COUNCIL")
    if la: hh["local_authority"] = la
    return fams, hh
DIRECT = {}
def lone(**k): return dict(P0, **k)
def direct():
    d = collections.OrderedDict()
    hh = dict(region="NORTH_WEST", rent=12000, tenure_type="RENT_FROM_COUNCIL", council_tax=2000, savings=0)
    def add(n, fams, h=hh, year=2025):
        d[n] = (year, [(p, dict(B0, **b)) for p, b in fams], h)
    w = lone(employment_income=20000, weekly_hours=37, employment_income_tax_paid=1000, ni_class_3=907.4, housing_benefit_reported=1)
    for reg in ("NORTH_WEST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        add("HB payroll tax 1000 C3 " + reg, [([w], {})], dict(hh, region=reg))
        add("HB no report C3 " + reg, [([dict(w, employment_income_tax_paid=-1)], {})], dict(hh, region=reg))
    add("HB payroll tax, partner C3", [([dict(w, ni_class_3=0), lone(ni_class_3=907.4, employment_income=9000, employment_income_tax_paid=300)], {})])
    add("HB payroll tax + pension 5000", [([dict(w, private_pension_income=5000)], {})])
    add("HB pension age payroll", [([dict(w, age=70, state_pension=9000)], {})])
    add("HB total NI entered 800, C3 907", [([dict(w, national_insurance=800)], {})])
    add("HB trader C2 179.4 2023", [([lone(self_employment_income=20000, ni_class_2=179.4, ni_class_3=907.4, housing_benefit_reported=1)], {})], hh, 2023)
    pen = lambda **k: lone(age=68, state_pension=12000, ni_class_3=907.4, housing_benefit_reported=1, **k)
    for cap in (15000, 16000, 16001, 20000):
        add(f"pensioner {cap} at home level only", [([pen()], {})], dict(hh, savings=cap))
        add(f"pensioner {cap} report only", [([pen()], dict(benunit_reported_capital=cap))])
        add(f"pensioner {cap} both, adult child", [([pen()], dict(benunit_reported_capital=cap)), ([lone(age=30)], dict(benunit_reported_capital=0))], dict(hh, savings=cap))
    add("P1 one 2023", [([lone(age=75, state_pension=2029.81, ni_class_3=907.4), lone(age=62, self_employment_income=14000.69, pension_credit_self_employment_deductions=594.3, private_pension_income=1040)], {})], dict(hh, region="WALES", rent=7800), 2023)
    add("P1 two 2024", [([lone(age=80, state_pension=3680, ni_class_3=907.4), lone(age=62, self_employment_income=14000.19, private_pension_income=3000)], {})], dict(hh, region="WALES", rent=7800), 2024)
    return d
def simulate(homes, year, keys=None, reform=None):
    from policyengine_uk import Simulation
    pe, bu, hh = {}, {}, {}
    pk = set(P0); 
    for f, h in homes:
        for m, b in f:
            for p in m: pk |= set(p)
    for i, (f, h) in enumerate(homes):
        names = []
        for j, (m, b) in enumerate(f):
            ns = [f"p{i}_{j}_{k}" for k in range(len(m))]; names += ns
            for n, p in zip(ns, m): pe[n] = {k: {year: v} for k, v in {**P0, **{q: 0 for q in pk - set(P0)}, **p}.items()}
            bu[f"b{i}_{j}"] = {"members": ns, **{k: {year: v} for k, v in b.items()}}
        hh[f"h{i}"] = {"members": names, **{k: {year: v} for k, v in h.items()}}
    s = Simulation(situation=dict(people=pe, benunits=bu, households=hh), reform=reform)
    res = [{} for _ in homes]
    for o in OUT:
        try: v = s.calculate(o, year, map_to="household") if o != "household_net_income" else s.calculate(o, year)
        except Exception as e: v = None; res[0]["ERR " + o] = repr(e)[:150]
        if v is not None:
            for i in range(len(homes)): res[i][o] = round(float(v[i]), 2)
    return res
def draws(kind, n, seed):
    r = random.Random(seed); return {y: [home(r, kind) for _ in range(n)] for y in range(2015, 2031)}
def worker(kind, n, seed, out, zero):
    res = {}
    for y, hs in draws(kind, n, seed).items():
        if zero:
            for f, h in hs:
                for m, b in f:
                    for p in m: p["ni_class_3"] = 0
        res[str(y)] = simulate(hs, y)
        if kind == "aw" and y in (2024, 2026):
            res[f"{y} reform"] = simulate(hs, y, reform={"gov.dwp.disability_premia.disability_single": {"2015-01-01.2035-12-31": 60}, "gov.dwp.universal_credit.elements.child.disabled.amount": {"2015-01-01.2035-12-31": 200}})
    if kind == "ni3":
        for y in (2018, 2024): res[f"{y} reform"] = simulate(draws(kind, n, seed)[y] if not zero else [([([dict(p, ni_class_3=0) for p in m], b) for m, b in f], h) for f, h in draws(kind, n, seed)[y]], y, reform={"gov.hmrc.national_insurance.class_1.rates.employee.main": {"2015-01-01.2035-12-31": 0.2}})
    for name, (y, f, h) in direct().items():
        if zero:
            for m, b in f:
                for p in m: p["ni_class_3"] = 0
        res["D " + name] = simulate([(f, h)], y)
    json.dump(res, open(out, "w"))
def both(kind, n, seed, zeros=(False, False)):
    t = tempfile.mkdtemp(); mt = t + "/main"; root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    subprocess.run(["git", "-C", root, "fetch", "--quiet", "--depth", "1", "origin", MAIN], check=True)
    subprocess.run(["git", "-C", root, "worktree", "add", "--quiet", "--detach", mt, MAIN], check=True)
    ps = []
    for tree, z, o in ((mt, zeros[0], t + "/m.json"), (root, zeros[1], t + "/b.json")):
        script = t + f"/w{len(ps)}.py"; open(script, "w").write(open(os.path.abspath(__file__)).read())
        ps.append(subprocess.Popen([sys.executable, script, kind, str(n), str(seed), o, str(int(z))], cwd=tree, env=dict(os.environ, PYTHONPATH=tree), stdout=subprocess.PIPE, stderr=subprocess.STDOUT))
    for p in ps:
        x = p.communicate()[0].decode()
        if p.returncode: return x[-3000:], None
    return json.load(open(t + "/m.json")), json.load(open(t + "/b.json"))
def short(h):
    f, hh = h; s = hh["region"][:8] + ("/" + hh.get("local_authority", "")[:6]) + f" r{hh['rent']} s{hh['savings']} "
    for m, b in f:
        s += "[" + ("UC " if b["would_claim_uc"] else "") + (f"cap{b['benunit_reported_capital']} " if b['benunit_reported_capital']>=0 else '')
        for p in m: s += "{" + ",".join(f"{k.replace('_category','').replace('employment_income','emp').replace('housing_benefit_reported','HB').replace('income_support_reported','IS').replace('childcare_expenses','cc').replace('weekly_hours','hrs').replace('_reported','')}={v}" for k, v in p.items() if v != P0.get(k)) + "}"
        s += "]"
    return s
def table(kind, n, seed, zeros=(False, False), losers=40, any_diff=False):
    a, b = both(kind, n, seed, zeros)
    if b is None: return a
    d = draws(kind, n, seed); L = []; c = collections.defaultdict(lambda: [0, 0, 0, 0, set()]); lose = []
    for y in a:
        for i, (x, z) in enumerate(zip(a[y], b[y])):
            diff = {k: round(z.get(k, 0) - x.get(k, 0), 2) if not k.startswith("ERR") else x[k] for k in x}
            diff = {k: v for k, v in diff.items() if isinstance(v, str) or abs(v) > .011}
            if y.startswith("D "): L.append(f"{y[2:]}: main net {x['household_net_income']} HB {x['housing_benefit']} inc {x['housing_benefit_applicable_income']} cap {x['housing_benefit_assessable_capital']} PC {x['pension_credit']} | " + " ".join(f"{k}:{v:+}" if not isinstance(v, str) else k + v for k, v in diff.items())); continue
            for k, v in diff.items():
                if isinstance(v, str): L.append(y + k + v); continue
                e = c[k]; e[0 if v > 0 else 1] += 1; e[2] = max(e[2], v); e[3] = min(e[3], v); e[4].add(y[:4])
            if (diff if any_diff else diff.get("household_net_income", 0) < 0): lose.append((y, i, diff))
    T = [f"homes {sum(len(v) for v in a.values())} losers {len(lose)}"]
    T += [f"{k}: up {e[0]} down {e[1]} max {e[2]} min {e[3]} years {len(e[4])} {min(e[4])}-{max(e[4])}" for k, e in c.items()]
    T += L
    for y, i, diff in lose[:losers]:
        T.append(f"{y}#{i} " + " ".join(f"{k[:22]}:{v:+}" for k, v in diff.items())[:190] + " || " + short(d[int(y[:4])][i]))
    return "\n".join(T)
def show(t, name):
    import pytest
    # pieces under the 400-character limit of the log
    lines = []
    for l in t.split("\n"):
        while l: lines.append(l[:380]); l = l[380:] and "   .." + l[380:]
    pytest.fail(f"TABLE {name}\n" + "\n".join(lines), pytrace=False)
if __name__ == "__main__" and len(sys.argv) > 4:
    worker(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5] == "1"); sys.exit()
def test_same_as_none():
    show(table("ni3", 110, 3525, (True, False), 24, True), "main with no Class 3 -> branch with Class 3")
def test_against_main():
    show(table("ni3", 110, 3525, (False, False), 0), "main -> branch, same Class 3")
def test_zero():
    show(table("ni3", 110, 3525, (True, True), 10, True).split("\nHB payroll")[0], "no Class 3 on either")
