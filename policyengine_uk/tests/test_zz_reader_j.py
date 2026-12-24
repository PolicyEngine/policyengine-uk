"""Throwaway check of documentation claims with made-up households. Not for merging."""
import ast, json, re, random, hashlib, traceback
from pathlib import Path
import numpy as np, pandas as pd, pytest
from policyengine_uk import Simulation, Microsimulation
from policyengine_uk.system import system

ROOT = Path(__file__).resolve().parents[2]
P = system.parameters
OUT = []
def say(*a): OUT.append(" ".join(str(x) for x in a))
def section(f):
    say("==", f.__name__)
    try: f()
    except Exception: say("CRASH", traceback.format_exc()[-900:])

def sit(people, year, hh=None, benunits=None):
    p = {f"p{i}": {k: {year: v} for k, v in d.items()} for i, d in enumerate(people)}
    h = {k: {year: v} for k, v in (hh or {"region": "LONDON"}).items()}
    b = benunits or [list(p)]
    return {"people": p, "benunits": {f"b{i}": {"members": m} for i, m in enumerate(b)},
            "households": {"h": {"members": list(p), **h}}}
def many(people, year):
    """each person alone in a household"""
    p = {f"p{i}": {k: {year: v} for k, v in d.items()} for i, d in enumerate(people)}
    return Simulation(situation={"people": p, "benunits": {f"b{i}": {"members": [n]} for i, n in enumerate(p)},
        "households": {f"h{i}": {"members": [n], "region": {year: "LONDON"}} for i, n in enumerate(p)}})

def notebook():
    n = json.loads((ROOT/"docs/book/programs/gov/hmrc/national-insurance.ipynb").read_text())
    env = {}
    for i, c in enumerate(n["cells"]):
        if c["cell_type"] != "code": continue
        tree = ast.parse("".join(c["source"])); last = tree.body.pop()
        exec(compile(tree, "cell", "exec"), env)
        val = eval(compile(ast.Expression(last.value), "cell", "eval"), env) if isinstance(last, ast.Expr) else exec(compile(ast.Module([last], []), "cell", "exec"), env)
        for o in c["outputs"]:
            d = o["data"]
            if "application/vnd.plotly.v1+json" in d:
                new = json.loads(val.to_json()); old = d["application/vnd.plotly.v1+json"]
                def ys(t):
                    y = t["y"]
                    if isinstance(y, dict):
                        import base64; y = np.frombuffer(base64.b64decode(y["bdata"]), dtype=y["dtype"]).tolist()
                    return t.get("name"), [round(float(v), 6) for v in y]
                a, b = [ys(t) for t in new["data"]], [ys(t) for t in old["data"]]
                say("cell", i, "chart same as stored:", a == b)
                if a != b:
                    for x, z in zip(a, b):
                        if x != z: say("   now", x, "stored", z)
            else:
                html = re.sub(r"\s+", " ", re.sub(r"<style.*?</style>", "", "".join(d["text/html"]), flags=re.S))
                now = re.sub(r"\s+", " ", val._repr_html_()); now = re.sub(r"<style.*?</style>", "", now)
                say("cell", i, "table same as stored:", re.findall(r"<td>.*?</td>", html) == re.findall(r"<td>.*?</td>", now))

def ni_years():
    W = {2020: (183,169,962,.12,.02,.138), 2021: (184,170,966.73,.12,.02,.138), 2022: (190,175,966.73,.1325,(7*.0325+5*.02)/12,.1505),
         2023: (241.73,175,966.73,.12,.02,.138), 2024: (241.73,175,966.73,.08,.02,.138), 2025: (241.73,5000/52,966.73,.08,.02,.15), 2026: (241.73,5000/52,966.73,.08,.02,.15)}
    C4 = {2020:(9500,50000,.09,.02),2021:(9568,50270,.09,.02),2022:(11908,50270,.0973,.0273),2023:(12570,50270,.09,.02),2024:(12570,50270,.06,.02),2025:(12570,50270,.06,.02),2026:(12570,50270,.06,.02)}
    SPT = {2020:6475,2021:6515,2022:6725,2023:6725,2024:6725,2025:6845,2026:7105}
    C2 = {2020:3.05,2021:3.05,2022:3.15,2023:3.45}
    for y in range(2015, 2032):
        spt = SPT.get(y, 5965)
        ppl = [dict(age=40, employment_income=60000), dict(age=40, employment_income=30000, benefits_in_kind=1000), dict(age=20, employment_income=30000), dict(age=24, employment_income=30000, is_apprentice=True), dict(age=70, employment_income=30000), dict(age=15, employment_income=30000), dict(age=16, employment_income=30000),
               dict(age=40, self_employment_income=60000), dict(age=40, self_employment_income=spt-1), dict(age=40, self_employment_income=spt), dict(age=40, self_employment_income=11908), dict(age=40, self_employment_income=11909), dict(age=40, self_employment_income=12570), dict(age=40, self_employment_income=12571),
               dict(age=40, employment_income=30000, self_employment_income=60000), dict(age=40, employment_income=0, ni_class_3=100), dict(age=40, employment_income=-500, self_employment_income=-500)]
        s = many(ppl, y); c = lambda v: np.asarray(s.calculate(v, y), float)
        e, pr, ad, er, a1, c2, c4, c3, ni, nr, tot, ne, ns = [c(v) for v in ("ni_class_1_employee","ni_class_1_employee_primary","ni_class_1_employee_additional","ni_class_1_employer","ni_class_1a","ni_class_2","ni_class_4","ni_class_3","national_insurance","ni_employer","total_national_insurance","ni_employee","ni_self_employed")]
        say(y, "emp60k", e[0].round(2), "er60k", er[0].round(2), "1A", a1[1].round(2), "er30k u21/appr/70/15/16", er[2:7].round(1).tolist(), "ee30k 70/15/16", e[4:7].round(1).tolist(),
            "c2 @", spt-1, spt, 11908, 11909, 12570, 12571, c2[8:14].round(2).tolist(), "c4 60k", c4[7].round(2), "mix c4", c4[14].round(2), "c3->ni", ni[15], "neg", ni[16])
        ok = np.allclose(ni, e+c2+c3+c4, atol=.02) and np.allclose(nr, er+a1, atol=.02) and np.allclose(tot, ni+nr, atol=.02) and np.allclose(ne, e) and np.allclose(ns, c2+c4, atol=.02)
        say("   totals table holds:", ok)
        if y in W:
            pt, st, uel, m, a, r = W[y]; lo, up, m4, a4 = C4[y]
            say("   hand employee", round(m*(uel-pt)*52 + a*(60000-uel*52), 2), "employer", round(r*(60000-st*52), 2), "class4", round(m4*(up-lo)+a4*(60000-up), 2), "class2", round(C2.get(y, 0)*52, 2))
    for v in ("ni_class_1_employee_primary","ni_class_1_employee_additional"):
        s = many([dict(age=40, employment_income=60000)], 2022); say("2022 monthly", v, [round(float(s.calculate(v, f"2022-{m:02d}")[0]), 2) for m in range(1, 13)])
        s = many([dict(age=40, employment_income=60000)], 2023); say("2023 monthly", v, [round(float(s.calculate(v, f"2023-{m:02d}")[0]), 2) for m in range(1, 13)])
    s = many([dict(age=40, employment_income=30000, is_full_year_category_a_director=True)], 2022); say("director 2022 30k", s.calculate("ni_class_1_employee", 2022))
    for age in (65.9, 66, 66.3, 66.6, 67):
        s = many([dict(age=age, self_employment_income=30000, employment_income=20000)], 2024); say("2024 age", age, "class4", s.calculate("ni_class_4", 2024), "class1", s.calculate("ni_class_1_employee", 2024), "employer", s.calculate("ni_class_1_employer", 2024))
    # losses
    st = sit([dict(age=40)], 2022); p = st["people"]["p0"]; p["age"] = {y: 40 for y in range(2021, 2027)}
    p["self_employment_income"] = {2021: 0, 2022: 30000, 2023: 30000, 2024: 30000}; p["trading_loss"] = {2021: 40000}; p["employment_income"] = {y: 20000 for y in (2021, 2022, 2023, 2024)}
    s = Simulation(situation=st)
    for y in (2021, 2022, 2023, 2024): say("loss", y, {v: float(s.calculate(v, y)[0]) for v in ("ni_class_4_trading_loss","ni_class_4_losses_brought_forward","ni_class_4_loss_relief","ni_class_4_profits","ni_class_4_losses_carried_forward","ni_class_4")})
    base = many([dict(age=40, employment_income=30000, benefits_in_kind=0)], 2026); wi = many([dict(age=40, employment_income=30000, benefits_in_kind=1000)], 2026)
    say("gov_tax with 1000 BIK minus without", float(wi.calculate("gov_tax", 2026)[0]-base.calculate("gov_tax", 2026)[0]), "income tax", float(wi.calculate("income_tax", 2026)[0]-base.calculate("income_tax", 2026)[0]), "1A", float(wi.calculate("ni_class_1a", 2026)[0]))
    say("class_3 parameters:", [x.name for x in P.gov.hmrc.national_insurance.get_descendants() if "class_3" in x.name])

def hbai():
    txt = (ROOT/"docs/book/validation/hbai.md").read_text()
    bad = []
    for line in txt.splitlines():
        if line.startswith("| `"):
            for path in re.findall(r"gov\.[a-z_A-Z.0-9]+", line):
                path = path.rstrip(".")
                try: P.get_child(path)
                except Exception: bad.append((line.split("`")[1], path))
    say("index paths that do not exist:", len(bad), bad)
    miss = [v for v in re.findall(r"`([a-z_0-9]+)`", txt.split("## Property income")[0].split("| HBAI component")[1]) if v not in system.variables]
    say("table variables that do not exist:", miss)
    from policyengine_uk.variables.household.income.hbai_household_net_income import HBAI_HOUSEHOLD_NET_INCOME_ADDS as A, HBAI_HOUSEHOLD_NET_INCOME_SUBTRACTS as S
    B = system.variables["hbai_benefits"].adds
    stud = {"childcare_grant","parents_learning_allowance","adult_dependants_grant","travel_grant","disabled_students_allowance","bursary_fund_16_to_19"}
    page = (set(B)-stud-{"healthy_start_vouchers_in_income"})|{"council_tax_benefit","scottish_child_payment"}
    say("state support on page not in income:", page-set(A), "| student part really in hbai_benefits:", stud <= set(B), "| in income:", stud & set(A))
    say("in income, not on page:", [a for a in A if a not in page and f"`{a}`" not in txt], "subtracted, not on page:", [a for a in S if f"`{a}`" not in txt])
    base = dict(age=19, employment_income=9000)
    names = ["student_payments","education_grants","access_fund","adult_ema","student_loans","childcare_grant","parents_learning_allowance","adult_dependants_grant","travel_grant","disabled_students_allowance","bursary_fund_16_to_19","education_maintenance_allowance","trading_loss","healthy_start_vouchers","scottish_child_payment","free_school_meals"]
    for y in (2023, 2026):
        row = {}
        for v in names:
            try:
                ent = system.variables[v].entity.key
                f = lambda amt: Simulation(situation=(lambda st: (st[{"person":"people","benunit":"benunits","household":"households"}[ent]][{"person":"p0","benunit":"b0","household":"h"}[ent]].update({v: {y: amt}}), st)[1])(sit([base], y))).calculate("hbai_household_net_income_before_reset_to_zero", y)[0]
                row[v] = round(float(f(1000)-f(0)), 1)
            except Exception as e: row[v] = repr(e)[:80]
        say(y, "HBAI income change for 1000 of:", row)

def uprating():
    st = sit([dict(age=40, savings_interest_income=1000, employment_income_before_lsr=1000, dividend_income=1000)], 2025); s = Simulation(situation=st)
    ons = P.get_child("gov.economic_assumptions.indices.ons.household_interest_income"); gdp = P.get_child("gov.economic_assumptions.indices.obr.per_capita.gdp")
    for y in (2026, 2028): say(y, "single household savings", float(s.calculate("savings_interest_income", y)[0]), "ONS index gives", 1000*ons(f"{y}-01-01")/ons("2025-01-01"), "GDP per head gives", 1000*gdp(f"{y}-01-01")/gdp("2025-01-01"))
    from policyengine_uk.data import UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
    H = [("LONDON","RENT_PRIVATELY"),("NORTH_EAST","RENT_FROM_COUNCIL"),("SCOTLAND","RENT_PRIVATELY"),("WALES","RENT_FROM_HA"),("NORTHERN_IRELAND","OWNED_WITH_MORTGAGE")]
    ids = np.arange(1, 6); amt = np.full(5, 1000.)
    for rule in (None, "obr_savings_income_2022_2025"):
        cols = ["employment_income","self_employment_income","dividend_income","private_pension_income","savings_interest_income","property_income","maintenance_income","spousal_maintenance_income","employee_pension_contributions","personal_pension_contributions","maintenance_expenses","student_loan_repayments","free_school_meals","rent","mortgage_interest_repayment","housing_service_charges"]
        t = {"person": {"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": 40}, "benunit": {"benunit_id": ids}, "household": {"household_id": ids, "household_weight": amt, "region": [h[0] for h in H], "tenure_type": [h[1] for h in H], "council_tax": amt}}
        for c in cols: t[system.variables[c].entity.key][c] = amt
        kw = {"savings_income_projection": rule} if rule else {}
        d = extend_single_year_dataset(UKSingleYearDataset(person=pd.DataFrame(t["person"]), benunit=pd.DataFrame(t["benunit"]), household=pd.DataFrame(t["household"]), fiscal_year=2024, **kw), P)
        for c in cols:
            if rule and c != "savings_interest_income": continue
            tb = system.variables[c].entity.key; g = []
            for y in range(2025, 2033):
                a = getattr(d[y-1], tb)[c].to_numpy(); b = getattr(d[y], tb)[c].to_numpy(); r = (b/a-1).round(4); g.append(r.tolist() if c == "rent" else float(r[0]))
            say(rule or "no rule", c, g)
    for name in ("obr.average_earnings","obr.per_capita.mixed_income","obr.per_capita.gdp","obr.per_capita.savings_income","obr.private_pension_index","obr.consumer_price_index","obr.social_rent","obr.mortgage_interest","obr.lagged_average_earnings"):
        q = P.get_child("gov.economic_assumptions.yoy_growth."+name); say("  yoy", name, [round(float(q(f"{y}-01-01")), 4) for y in range(2025, 2033)])

def student_notebook():
    from policyengine_uk.data import UKSingleYearDataset
    import contextlib, io
    plans = ["NONE","PLAN_1","PLAN_2","PLAN_4","PLAN_5","POSTGRADUATE"]; ids = np.arange(1, 7)
    ds = UKSingleYearDataset(person=pd.DataFrame({"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": 30, "employment_income": 40000., "student_loan_plan": plans, "student_loan_repayments": 500.}),
        benunit=pd.DataFrame({"benunit_id": ids}), household=pd.DataFrame({"household_id": ids, "household_weight": ids*1e6, "region": "LONDON", "tenure_type": "RENT_PRIVATELY", "council_tax": 1500., "rent": 9000.}), fiscal_year=2024)
    n = json.loads((ROOT/"docs/book/validation/student-loan-repayments.ipynb").read_text()); env = {}
    import policyengine_uk
    real = policyengine_uk.Microsimulation; policyengine_uk.Microsimulation = lambda: real(dataset=ds)
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            for c in n["cells"]:
                if c["cell_type"] == "code": exec("".join(c["source"]), env)
    finally: policyengine_uk.Microsimulation = real
    say(buf.getvalue()); say("modelled", env["modelled"].tolist())
    s = many([dict(age=23, employment_income=40000, student_loan_plan="PLAN_5")], 2025)
    for y in (2025, 2026, 2027, 2028): 
        s = many([dict(age=23, employment_income=40000, student_loan_plan="PLAN_5")], y); say("Plan 5 at 40000 in", y, s.calculate("student_loan_repayment", y), "threshold", P.gov.hmrc.student_loans.thresholds.plan_5(f"{y}-04-30"))

def labour():
    import inspect
    from policyengine_uk.dynamics import labour_supply as l
    say({n: inspect.signature(getattr(l, n)).parameters["target_variable"].default for n in ("apply_labour_supply_responses","apply_progression_responses")})

def households():
    rnd = random.Random(20261224); rows = []
    regions = ["LONDON","NORTH_WEST","WALES","SCOTLAND","NORTHERN_IRELAND"]
    pick = lambda: rnd.choice([0, 0, -2000, 5000, 6725, 9500, 11908, 12570, 12571, 30000, 50270, 50271, 100000, 125140, round(rnd.uniform(0, 90000), 2)])
    outs = ["national_insurance","ni_employer","gov_tax","household_net_income","hbai_household_net_income_before_reset_to_zero","hbai_household_net_income_ahc"]
    for y in range(2015, 2032):
        ppl, bus, hhs = {}, {}, {}
        for h in range(18):
            shape = rnd.choice(["single","couple","couple+kids","two families"]); mem = []; b1 = []; b2 = []
            for a in range({"single":1,"couple":2,"couple+kids":2,"two families":3}[shape]):
                n = f"h{h}a{a}"; ppl[n] = {k: {y: v} for k, v in dict(age=rnd.choice([18, 20, 24, 40, 65, 66, 67, 80]), employment_income=max(pick(), 0), self_employment_income=pick(), savings_interest_income=max(pick(), 0)/20, benefits_in_kind=rnd.choice([0, 0, 1500]), private_pension_income=rnd.choice([0, 8000]), trading_loss=rnd.choice([0, 0, 4000]), student_loan_plan=rnd.choice(["NONE","PLAN_1","PLAN_2","PLAN_5"])).items()}
                mem.append(n); (b2 if shape == "two families" and a == 2 else b1).append(n)
            if shape == "couple+kids":
                for k in range(rnd.choice([1, 2, 3])): n = f"h{h}k{k}"; ppl[n] = {"age": {y: rnd.choice([0, 3, 9, 15])}}; mem.append(n); b1.append(n)
            bus[f"b{h}"] = {"members": b1}
            if b2: bus[f"b{h}x"] = {"members": b2}
            hhs[f"h{h}"] = {"members": mem, "region": {y: rnd.choice(regions)}, "rent": {y: rnd.choice([0, 9000])}, "council_tax": {y: 1500}, "mortgage_interest_repayment": {y: rnd.choice([0, 3000])}}
        for tag, reform in (("law", None), ("reform", {"gov.hmrc.national_insurance.class_1.rates.employee.main": {f"{y}-01-01.{y+1}-12-31": .11}})):
            s = Simulation(situation={"people": ppl, "benunits": bus, "households": hhs}, reform=reform)
            v = [np.asarray(s.calculate(o, y, map_to="household"), float).round(1) for o in outs]
            rows.append((y, tag, [float(x.sum().round(1)) for x in v], hashlib.sha256(repr([x.tolist() for x in v]).encode()).hexdigest()[:10]))
    say("306 homes, each year: sums of", outs)
    for r in rows: say(*r)
    say("all rows hash", hashlib.sha256(repr(rows).encode()).hexdigest()[:16])

def test_reader():
    import base64, zlib
    for f in (notebook, ni_years, hbai, uprating, student_notebook, labour, households): section(f)
    b = base64.b64encode(zlib.compress("\n".join(OUT).encode(), 9)).decode()
    pytest.fail("\n" + "\n".join("ZZ" + b[i:i+380] for i in range(0, len(b), 380)) + "\nZZEND", pytrace=False)
