"""Throwaway comparison of two commits over drawn households."""
import collections, json, os, random, subprocess, sys, tempfile
MAIN = "3e1d734e204a40e327b9eda004c1a53c8058f0fa"
NATIONS = [("NORTH_WEST", "MAIDSTONE"), ("WALES", "CARDIFF"), ("SCOTLAND", "GLASGOW_CITY"), ("NORTHERN_IRELAND", None),
           ("LONDON", "MERTON"), ("LONDON", "KINGSTON_UPON_THAMES"), ("LONDON", "NEWHAM"), ("LONDON", "WESTMINSTER"), ("SOUTH_EAST", "OXFORD")]
OUT = ["household_net_income", "universal_credit", "housing_benefit", "income_support", "council_tax_benefit", "simulated_council_tax_reduction_benunit",
       "pension_credit", "savings_credit", "guarantee_credit", "tax_free_childcare", "child_tax_credit", "working_tax_credit", "esa_income", "jsa_income", "maintenance_loan", "winter_heating_payment",
       "warm_home_discount", "tv_licence", "benefit_cap_reduction", "child_benefit", "income_tax", "national_insurance", "free_school_meals",
       "winter_fuel_payment", "disability_premium", "housing_benefit_applicable_income_childcare_element", "extended_childcare_entitlement"]
P0 = dict(age=40, employment_income=0, self_employment_income=0, weekly_hours=0, private_pension_income=0, state_pension=0, dla_sc_category="NONE", dla_m_category="NONE",
          pip_dl_category="NONE", pip_m_category="NONE", attendance_allowance=0, armed_forces_independence_payment=0, incapacity_benefit_reported=0, sda_reported=0,
          esa_contrib_reported=0, is_blind=False, is_disabled_for_benefits=False, uc_limited_capability_for_work=False, receives_limited_capability_for_work_credits=False,
          childcare_expenses=0, housing_benefit_reported=0, income_support_reported=0, current_education="NOT_IN_EDUCATION", ni_class_3=0, employment_income_tax_paid=-1,
          spousal_maintenance_income=0, savings_interest_income=0, employee_pension_contributions=0)
B0 = dict(would_claim_uc=False)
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
        fams.append((adults + kids, bu))
    hh = dict(region=reg, rent=r.choice([0, 5200, 7800, 12000]), council_tax=r.choice([1200, 1800, 2600]), savings=r.choice([0, 0, 0, 5999, 6000, 11000, 16000, 16001, 20000]), tenure_type="RENT_FROM_COUNCIL")
    if la: hh["local_authority"] = la
    return fams, hh
DIRECT = {}
def lone(**k): return dict(P0, **k)
def direct():
    d = collections.OrderedDict()
    kid8 = lone(age=8, childcare_expenses=9100); kid16 = lone(age=16, dla_m_category="LOWER", current_education="UPPER_SECONDARY")
    w = lone(employment_income=30000, weekly_hours=37, housing_benefit_reported=1)
    hh = dict(region="NORTH_EAST", rent=12000, tenure_type="RENT_FROM_COUNCIL", council_tax=1800, savings=0)
    def add(n, people, h=hh, year=2024, **bu): d[n] = (year, [(people, dict(B0, **bu))], h)
    for y in (2017, 2024, 2025, 2026):
        add(f"partner ESA contrib {y}", [w, lone(esa_contrib_reported=5000), kid8, kid16], year=y)
        add(f"partner ESA contrib, both kids no DLA {y}", [w, lone(esa_contrib_reported=5000), kid8, dict(kid16, dla_m_category="NONE")], year=y)
    add("partner flagged disabled", [w, lone(is_disabled_for_benefits=True), kid8, kid16])
    add("partner LCW assessed", [w, lone(uc_limited_capability_for_work=True), kid8, kid16])
    add("partner LCWRA assessed+ESA support", [w, lone(esa_contrib_reported=6000, esa_includes_support_component=True), kid8, kid16])
    add("partner PIP", [w, lone(pip_m_category="STANDARD"), kid8, kid16])
    add("partner fit, not working", [w, lone(), kid8, kid16])
    add("lone parent works", [w, kid8, kid16])
    add("lone parent, hours not entered", [dict(w, weekly_hours=0), kid8, kid16])
    add("lone parent on maternity pay", [dict(w, weekly_hours=0, employment_income=0, statutory_maternity_pay=9000), kid8, kid16])
    add("two kids 16 DLA paid", [w, dict(kid16, childcare_expenses=9100), dict(kid16, childcare_expenses=9100)])
    sc = dict(hh, region="SCOTLAND"); 
    for y in (2023, 2024, 2025, 2026):
        add(f"Scot IS lone parent PIP mob {y}", [lone(pip_m_category="STANDARD", income_support_reported=1, housing_benefit_reported=1), lone(age=7)], sc, y)
        add(f"Scot UC child 8 DLA {y}", [lone(), lone(age=8, dla_sc_category="MIDDLE")], sc, y, would_claim_uc=True)
    for y in (2020, 2024): add(f"IS lone parent PIP {y}", [lone(pip_m_category="STANDARD", income_support_reported=1), lone(age=3)], hh, y)
    add("student PIP partner", [lone(age=25, current_education="TERTIARY"), lone(pip_m_category="STANDARD")], year=2026)
    add("student blind", [lone(age=25, current_education="TERTIARY", is_blind=True)], year=2026)
    add("student with IB", [lone(age=25, current_education="TERTIARY", incapacity_benefit_reported=4000)], year=2026)
    add("Merton partner PIP named no", [lone(employment_income=9000, weekly_hours=16), lone(pip_m_category="STANDARD")], dict(hh, region="LONDON", local_authority="MERTON"), 2026)
    add("Newham PIP", [lone(employment_income=9000, weekly_hours=16, pip_m_category="STANDARD")], dict(hh, region="LONDON", local_authority="NEWHAM"), 2026)
    add("Newham ESA+PIP", [lone(employment_income=5000, weekly_hours=10, pip_m_category="STANDARD", esa_contrib_reported=4500)], dict(hh, region="LONDON", local_authority="NEWHAM"), 2026)
    add("Wales AA pensioner works 16", [lone(age=70, attendance_allowance=3000, employment_income=12000, weekly_hours=16, housing_benefit_reported=1)], dict(hh, region="WALES"), 2026)
    add("Wales 1 adult ESA+DLA", [lone(dla_sc_category="LOWER", esa_contrib_reported=4500, housing_benefit_reported=1)], dict(hh, region="WALES"), 2025)
    add("TFC child 13 DLA", [dict(w, housing_benefit_reported=0), lone(age=13, dla_m_category="LOWER", childcare_expenses=9100)], year=2025)
    d.clear()
    big = lone(employment_income=30000, weekly_hours=37, housing_benefit_reported=1)
    add("maternity: SMP 20000 partner works", [big, lone(statutory_maternity_pay=8000), kid8, kid16])
    add("lone parent SMP 24000", [dict(w, weekly_hours=0, employment_income=0, statutory_maternity_pay=24000), kid8, kid16])
    add("exception entered", [big, lone(esa_contrib_reported=5000), kid8, kid16], housing_benefit_childcare_work_exception=True)
    add("pension-age couple, one works, other ESA-less AA", [dict(big, age=70), lone(age=70, attendance_allowance=3000), kid8, kid16])
    add("adult-only expenses", [dict(w, childcare_expenses=9100), dict(kid8, childcare_expenses=0), kid16])
    add("adult-only expenses partner fit", [dict(w, childcare_expenses=9100), lone(), dict(kid8, childcare_expenses=0), kid16])
    add("kid16 blind no DLA partner ESA", [w, lone(esa_contrib_reported=5000), kid8, dict(kid16, dla_m_category="NONE", is_blind=True)])
    add("kid16 flagged partner ESA", [w, lone(esa_contrib_reported=5000), kid8, dict(kid16, is_disabled_for_benefits=True)])
    add("disability_premium entered 1000", [lone(employment_income=9000, weekly_hours=16)], dict(hh, region="WALES"), 2026, disability_premium=1000)
    add("NI PIP 2016", [lone(pip_m_category="STANDARD", private_pension_income=9000, housing_benefit_reported=1)], dict(hh, region="NORTHERN_IRELAND"), 2016)
    add("Mixed age 60 PIP 70", [lone(age=60, pip_m_category="STANDARD", housing_benefit_reported=1), lone(age=70, private_pension_income=9000)], dict(hh, region="WALES"), 2024)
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
    if kind == "aw":
        for name, (y, f, h) in direct().items(): res["D " + name] = simulate([(f, h)], y)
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
        s += "[" + ("UC " if b["would_claim_uc"] else "")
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
            if y.startswith("D "): L.append(f"{y[2:]}: main net {x['household_net_income']} HB {x['housing_benefit']} cc {x['housing_benefit_applicable_income_childcare_element']} | " + " ".join(f"{k}:{v:+}" if not isinstance(v, str) else k + v for k, v in diff.items())); continue
            for k, v in diff.items():
                if isinstance(v, str): L.append(y + k + v); continue
                e = c[k]; e[0 if v > 0 else 1] += 1; e[2] = max(e[2], v); e[3] = min(e[3], v); e[4].add(y[:4])
            if any(isinstance(diff.get(k),float) and diff[k]<0 for k in ("council_tax_benefit","universal_credit","income_support","child_tax_credit")) or any(k in diff for k in ("warm_home_discount","winter_heating_payment")): lose.append((y, i, diff))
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
def test_table():
    show(table("aw", 130, 77), "aw")
