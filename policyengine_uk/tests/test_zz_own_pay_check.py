"""Throwaway check: made-up homes, main's formulas against the repair."""
import hashlib, importlib.util, json, pathlib, random
import numpy as np, pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

HERE = pathlib.Path(__file__).parent
def load(name):
    spec = importlib.util.spec_from_file_location("zz_" + name, HERE / f"zz_main_{name}.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return getattr(m, "maintenance_loan_" + name)
class Main(Reform):
    def apply(self):
        self.update_variable(load("household_income")); self.update_variable(load("sponsor_income"))

A = "maintenance_loan_household_income"
GR = ["adult_dependants_grant", "parents_learning_allowance", "childcare_grant", "travel_grant"]
V = [A, "maintenance_loan"] + GR
REG = ["NORTH_EAST", "LONDON", "EAST_OF_ENGLAND", "SOUTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
WORK = ("employment_income", "employment_expenses", "payroll_giving", "employee_pension_contributions")

def amt(r, hi, p=.6): return round(r.uniform(0.01, hi), 2) if r.random() < p else 0
def grown(r, age, pay):
    d = {"age": age, "employment_income": amt(r, pay, .75), "savings_interest_income": amt(r, 9000, .3),
         "dividend_income": amt(r, 9000, .2), "private_pension_income": amt(r, 12000, .2 if age < 55 else .7)}
    return d
def stud(r, age, hi=25000):
    d = grown(r, age, r.choice([hi, 3000, 90000 if r.random() < .1 else hi]))
    d["study"] = r.choice(["in_HE", "in_HE", "current_education", "earlier"])
    x = r.random()
    if d["employment_income"]:
        if x < .15: d["employment_expenses"] = round(d["employment_income"] * r.random() * .5, 2)
        elif x < .25: d["payroll_giving"] = round(d["employment_income"] * r.random() * .3, 2)
        elif x < .45: d["employee_pension_contributions"] = round(d["employment_income"] * .08, 2)
        elif x < .55: d["personal_pension_contributions"] = round(d["employment_income"] * .1, 2)
    if r.random() < .5: d.update(travel_grant_abroad_placement=True, travel_grant_eligible_expenses=round(r.uniform(300, 5000), 2))
    d["childcare_grant_full_time_student"] = True
    return d
def kid(r): return {"age": r.randint(0, 13), "childcare_expenses": amt(r, 12000)}
def par(d): return {**d, "is_parent": True}
def step(r, year):  # partner pay on, or a penny under, a whole number of loan steps
    return 25000 + r.randint(1, 1500) * 6.84 - r.choice([0, .01])
KINDS = {
 "alone": lambda r: [[stud(r, r.randint(18, 70))]],
 "couple": lambda r: [[stud(r, r.randint(18, 64)), grown(r, r.randint(18, 75), 70000)]],
 "couple at step": lambda r: [[stud(r, r.randint(25, 59)), {"age": 40, "employment_income": round(step(r, 0), 2)}]],
 "couple kids": lambda r: [[par(stud(r, r.randint(20, 45))), par(grown(r, r.randint(20, 45), 30000)), *[kid(r) for _ in range(r.randint(1, 3))]]],
 "lone": lambda r: [[par(stud(r, r.randint(20, 45))), *[kid(r) for _ in range(r.randint(1, 3))]]],
 "parents": lambda r: [[grown(r, 50, 60000), grown(r, r.randint(45, 52), 40000)][: r.randint(1, 2)], [stud(r, r.randint(18, 26))]],
 "parents+sibling student": lambda r: [[grown(r, 49, 60000)], [stud(r, r.randint(18, 24))], [stud(r, r.randint(18, 24))]],
 "in family": lambda r: [[grown(r, 47, 40000), stud(r, r.randint(18, 19)), kid(r)]],
 "both study": lambda r: [[stud(r, r.randint(20, 40)), stud(r, r.randint(20, 40))]],
 "two families": lambda r: [[par(grown(r, 48, 50000)), kid(r)], [stud(r, 24), grown(r, 25, 50000)], [stud(r, 21)]],
}
def expected(kind, fam, f, n):
    """Schedule 4 paras 3 and 4 from the inputs alone (no kids' £1,130, pensions not deducted: limits)."""
    inc = lambda p, own: sum(p.get(k, 0) for k in ("savings_interest_income", "dividend_income", "private_pension_income")) + (0 if own else max(0, p.get("employment_income", 0) - p.get("employment_expenses", 0) - p.get("payroll_giving", 0)))
    me = fam[f][n]
    total = sum(inc(p, q == n) for q, p in enumerate(fam[f]))
    if kind.startswith("parents") and me["age"] < 25 or kind == "two families" and f == 2: total += sum(inc(p, False) for p in fam[0])
    if kind == "in family": total *= 2
    return total

def build(year, count):
    """All kinds in one simulation, each home twice: as drawn, and with the student's pay taken away."""
    people, bus, homes, about = {}, {}, {}, []
    draws = [(kind, k, zero) for kind in KINDS for k in range(count) for zero in (False, True)]
    for h, (kind, k, zero) in enumerate(draws):
        r = random.Random(f"check {kind} {year} {k}")
        fam = KINDS[kind](r); region = r.choice(REG); members = []; uc = r.random() < .3
        for f, family in enumerate(fam):
            names = []
            for n, p in enumerate(family):
                name = f"p{h}_{f}_{n}"; names.append(name); q = dict(p); s = q.pop("study", None)
                if zero and s: q = {k_: v for k_, v in q.items() if k_ not in WORK}
                row = {k_: {year: v} for k_, v in q.items()}
                row["is_household_head"] = {year: f == n == 0}
                if s == "in_HE": row["in_HE"] = {year: True}
                if s == "earlier": row["in_HE"] = {year - 1: True}
                if s == "current_education": row["current_education"] = {year: "TERTIARY"}
                people[name] = row; about.append((h, s, p, fam, f, n, uc, kind, zero))
            bus[f"b{h}_{f}"] = {"members": names, "would_claim_uc": {year: uc}, "would_claim_tfc": {year: False}}
            members += names
        homes[f"h{h}"] = {"members": members, "region": {year: region}}
    return {"people": people, "benunits": bus, "households": homes}, about

def show(tag, out):
    t = json.dumps(out, default=str)
    pytest.fail("\n".join(f"{tag[:12]}|" + t[i:i + 360] for i in range(0, len(t), 360)), pytrace=False)

@pytest.mark.parametrize("year", range(2015, 2031))
def test_zz_homes(year):
    out = dict(homes=140, students=0, workers=0, bad={}); mv = {}
    def bad(what, *x): out["bad"].setdefault(what, [0]); out["bad"][what][0] += 1; len(out["bad"][what]) < 3 and out["bad"][what].append(x)
    sit, about = build(year, 14)
    sims = [Simulation(situation=sit, reform=Main), Simulation(situation=sit)]
    g = lambda s, v: np.asarray(s.calculate(v, year), dtype=float)
    R = {v: [g(s, v) for s in sims] for v in V}
    H = [g(s, "household_net_income") for s in sims]
    out["digest"] = [hashlib.sha256(b"".join(np.round(R[v][k], 2).tobytes() for v in V)).hexdigest()[:10] for k in (0, 1)]
    twin = {(a[0], a[4], a[5]): i for i, a in enumerate(about)}
    for i, (h, s, p, fam, f, n, uc, kind, zero) in enumerate(about):
        w = bool(s) and p["employment_income"] > 0 and not zero
        for v in V:
            o, x = R[v][0][i], R[v][1][i]; d = round(x - o, 2)
            if zero:
                if d and not (kind == "parents+sibling student"): bad("moved without pay", kind, i, v, d)
                continue
            z = R[v][1][twin[(h + 1, f, n)]]
            if d:
                m = mv.setdefault(kind[:12] + " " + v[:15], [0, d, d]); m[0] += 1; m[1] = min(m[1], d); m[2] = max(m[2], d)
                if not w: bad("moved", kind, i, v, d)
                if v != A and d < 0: bad("fell", kind, i, v, d)
            if s and kind != "both study" and not (v == "childcare_grant" and uc) and abs(x - z) > (.011 if v == A else .005):
                bad("pay matters " + v[-14:], kind, i, round(x, 2), round(z, 2), p["employment_income"])
        if zero: continue
        out["students"] += bool(s); out["workers"] += w
        if s and year < 2029:
            e = expected(kind, fam, f, n)
            if abs(R[A][1][i] - e) > .011: bad("law", kind, i, round(R[A][1][i], 2), round(e, 2), round(R[A][0][i], 2))
    dg = sum(np.bincount([a[0] for a in about], R[v][1] - R[v][0]) for v in GR)
    if np.abs(H[1] - H[0] - dg).max() > .05: bad("home")
    out["moves"] = mv
    show(f"y{year}", out)

def test_zz_odd_inputs():
    """Single homes, main then repair."""
    y = 2024; P = {"age": 32, "employment_income": 25000}
    def run(fams, **home):
        ppl, bu = {}, {}
        for f, fam in enumerate(fams):
            for n, p in enumerate(fam): ppl[f"p{f}{n}"] = {k: {y: v} for k, v in {**p, "is_household_head": f == n == 0}.items()}
            bu[f"b{f}"] = {"members": [f"p{f}{n}" for n in range(len(fam))], "would_claim_uc": {y: False}}
        sit = {"people": ppl, "benunits": bu, "households": {"h": {"members": list(ppl), "region": {y: "NORTH_WEST"}, **{k: {y: v} for k, v in home.items()}}}}
        res = []
        for ref in (Main, None):
            s = Simulation(situation=sit, reform=ref) if ref else Simulation(situation=sit)
            res.append([[round(float(x), 2) for x in s.calculate(v, y)] for v in (A, "maintenance_loan")] + [round(float(s.calculate("household_net_income", y)[0]), 2)])
        return res
    S = {"age": 30, "in_HE": True}
    out = {
     "issue": run([[{**S, "employment_income": 2105}, P]]),
     "15000": run([[{**S, "employment_income": 15000}, P]]),
     "pension": run([[{**S, "employment_income": 8000, "employee_pension_contributions": 1000}, P]]),
     "sacrifice": run([[{**S, "employment_income": 8000, "pension_contributions_via_salary_sacrifice": 1000}, P]]),
     "expenses>pay+ssp": run([[{**S, "employment_income": 500, "employment_expenses": 900, "statutory_sick_pay": 1200}, P]]),
     "loss": run([[{**S, "employment_income": 8000, "trading_loss": 9000, "savings_interest_income": 2000}, P]]),
     "sole": run([[{**S, "self_employment_income": 6000}, P]]),
     "sole+pay": run([[{**S, "self_employment_income": 6000, "employment_income": 4000}, P]]),
     "carer": run([[{**S, "employment_income": 4000, "carers_allowance_reported": 4000}, P]]),
     "entered": run([[{**S, "employment_income": 4000, A: 31000}, P]]),
     "sponsor entered": run([[{"age": 50, "employment_income": 40000}], [{"age": 20, "in_HE": True, "employment_income": 4000, "maintenance_loan_sponsor_income": 30000}]]),
     "sponsor entered same family": run([[{"age": 50, "employment_income": 40000}, {"age": 19, "in_HE": True, "employment_income": 4000, "maintenance_loan_sponsor_income": 30000}]]),
     "renting": run([[{"age": 50, "employment_income": 40000}], [{"age": 20, "in_HE": True, "employment_income": 4000}]], tenure_type="RENT_PRIVATELY"),
     "lone parent in family": run([[{"age": 48, "employment_income": 30000}, {"age": 19, "in_HE": True, "employment_income": 5000}]]),
     "lone parent own family": run([[{"age": 48, "employment_income": 30000}], [{"age": 19, "in_HE": True, "employment_income": 5000}]]),
     "partner pension": run([[S, {**P, "employment_income": 30000, "employee_pension_contributions": 2000}]]),
     "net_income entered": run([[{**S, "employment_income": 4000, "net_income": 7000}, {**P, "net_income": 25000}]]),
     "big pay": run([[{**S, "employment_income": 180000.37}, {**P, "employment_income": 25006.83}]]),
    }
    show("odd", out)

def test_zz_everything():
    """Every yearly variable of 280 homes in 2025."""
    moved, year = {}, 2025
    sit, _ = build(year, 14)
    a, b = Simulation(situation=sit, reform=Main), Simulation(situation=sit)
    for name, var in b.tax_benefit_system.variables.items():
        if str(var.definition_period) != "year" or var.value_type not in (float, int, bool): continue
        try: x, z = (np.asarray(s.calculate(name, year), dtype=float) for s in (a, b))
        except Exception as e: moved["ERR " + type(e).__name__] = moved.get("ERR " + type(e).__name__, 0) + 1; continue
        k = int((np.abs(x - z) > .02).sum())
        if k: moved[name] = k
    show("all", moved)

@pytest.mark.parametrize("pay", [0, 5000, 22000])
def test_zz_childcare_block(pay):
    y = 2025
    s = Simulation(situation={"people": {"a": {"age": {y: 30}, "in_HE": {y: True}, "is_parent": {y: True}, "childcare_grant_full_time_student": {y: True}, "employment_income": {y: pay}}, "k": {"age": {y: 3}, "childcare_expenses": {y: 6000}}},
        "benunits": {"b": {"members": ["a", "k"], "would_claim_uc": {y: False}, "would_claim_tfc": {y: False}}}, "households": {"h": {"members": ["a", "k"], "region": {y: "NORTH_WEST"}}}})
    show(f"p{pay}", {v: float(np.sum(s.calculate(v, y))) for v in ("childcare_grant", A, "tax_free_childcare", "uc_childcare_element", "WTC_childcare_element", "universal_credit", "childcare_grant_eligible")})
