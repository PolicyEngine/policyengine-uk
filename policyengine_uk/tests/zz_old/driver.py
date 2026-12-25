import sys, pickle, warnings, random
warnings.filterwarnings("ignore")
import numpy as np
root, year, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
sys.path.insert(0, root)
import policyengine_uk
assert policyengine_uk.__file__.startswith(root), policyengine_uk.__file__
from policyengine_uk import Simulation

PLANS = ["PLAN_2"] * 5 + ["NONE", "PLAN_1", "PLAN_4", "PLAN_5", "POSTGRADUATE"]
KINDS = ["single", "couple", "couple_children", "lone_parent", "two_families", "grown_child", "loss", "pensioner", "savings", "student", "pension_saver", "benefits_in_kind"]
COUNTRIES = {"ENGLAND": "LONDON", "SCOTLAND": "SCOTLAND", "WALES": "WALES", "NORTHERN_IRELAND": "NORTHERN_IRELAND"}
r = random.Random(3697)
people, bus, hhs, tag = {}, {}, {}, []
for i in range(624):
    kind = KINDS[i % 12]; country = list(COUNTRIES)[(i // 12) % 4]
    pay = lambda: round(r.choice([r.uniform(0, 21000), r.uniform(21000, 60000), r.uniform(21000, 60000), r.uniform(21000, 60000), r.uniform(60000, 160000)]), 2)
    def person(name, **kw):
        kw.setdefault("age", r.randint(22, 58)); kw.setdefault("student_loan_plan", r.choice(PLANS))
        if r.random() < 0.3: kw["student_loan_balance"] = r.choice([300, 900, 5000, 45000])
        people[name] = kw; tag.append((kind, country)); return name
    a = person(f"a{i}", employment_income=pay()); units = [[a]]
    if kind in ("couple", "couple_children", "two_families"): units[0].append(person(f"b{i}", employment_income=pay()))
    if kind in ("couple_children", "lone_parent"):
        for c in range(r.randint(1, 3)): units[0].append(person(f"c{i}_{c}", age=r.randint(0, 15), student_loan_plan="NONE"))
    if kind == "two_families": units.append([person(f"d{i}", employment_income=pay())])
    if kind == "grown_child": people[a]["age"] = 55; units.append([person(f"g{i}", age=24, employment_income=pay(), student_loan_plan="PLAN_2")])
    if kind == "loss": people[a].update(self_employment_income=round(r.uniform(20000, 60000), 2), property_income=1500, employment_income=round(r.uniform(0, 20000), 2)); people[a]["trading_loss"] = 5000
    if kind == "pensioner": people[a].update(age=r.randint(67, 80), employment_income=0, private_pension_income=pay(), state_pension_reported=9000)
    if kind == "savings": people[a].update(savings_interest_income=r.choice([500, 2500, 9000]), dividend_income=r.choice([0, 4000]))
    if kind == "student": people[a].update(age=20, employment_income=r.choice([0, 6000, 30000]), current_education="TERTIARY", student_loan_plan="PLAN_2")
    if kind == "pension_saver": people[a].update(employee_pension_contributions=2000, personal_pension_contributions=1500)
    if kind == "benefits_in_kind": people[a].update(benefits_in_kind=3000, gift_aid=300)
    names = []
    for u, m in enumerate(units):
        bus[f"u{i}_{u}"] = {"members": m, "would_claim_uc": r.random() < 0.8, "would_claim_child_benefit": True}; names += m
    hhs[f"h{i}"] = {"members": names, "region": COUNTRIES[country], "rent": r.choice([0, 7200, 12000]), "council_tax": 1500}
from policyengine_uk.system import system
def wrap(d):
    return {k: {x: (v if x == "members" else {year: v}) for x, v in e.items() if x == "members" or x in system.variables} for k, e in d.items()}
sim = Simulation(situation={"people": wrap(people), "benunits": wrap(bus), "households": wrap(hhs)})
res = {}
for name in sorted(sim.tax_benefit_system.variables):
    try: v = np.asarray(sim.calculate(name, year)); res[name] = v if v.dtype.kind in "fiub" else v.astype(str)
    except Exception as e: res[name] = f"{type(e).__name__}"
plans = np.array([str(p["student_loan_plan"]) for p in people.values()])
par = sim.tax_benefit_system.parameters(str(year)).gov.hmrc.student_loans
pickle.dump(dict(res=res, tag=tag, plan=plans, n=len(hhs), H=par.interest_rates.plan_2.upper_threshold, L=par.thresholds.plan_2, dropped=sorted({x for e in list(people.values()) + list(bus.values()) + list(hhs.values()) for x in e if x != "members" and x not in system.variables})), open(out, "wb"))
if year == 2026:  # options
    U = "gov.hmrc.student_loans.interest_rates.plan_2."; O = {
      "none": None, "upper 2026=60000": {U + "upper_threshold": {"2026": 60000}}, "upper 2026-04-06.2027-04-05=60000": {U + "upper_threshold": {"2026-04-06.2027-04-05": 60000}},
      "upper 2026-09-01.2027-08-31=60000": {U + "upper_threshold": {"2026-09-01.2027-08-31": 60000}}, "upper 2026-01-01.2100-12-31=60000": {U + "upper_threshold": {"2026-01-01.2100-12-31": 60000}},
      "extra 2026=0.05": {U + "additional_rate": {"2026": 0.05}}, "extra 2015=0.03": {U + "additional_rate": {"2015": 0.03}}, "lower 2026=25000": {"gov.hmrc.student_loans.thresholds.plan_2": {"2026": 25000}},
      "rpi growth 2029=0.10": {"gov.economic_assumptions.yoy_growth.obr.rpi": {"2029": 0.10}}, "rpi growth 2030=0.10": {"gov.economic_assumptions.yoy_growth.obr.rpi": {"2030": 0.10}}}
    o = {}
    for k, ref in O.items():
        s = Simulation(situation={"people": {"p": {"age": {y: 38 for y in range(2015, 2033)}, "student_loan_plan": {y: "PLAN_2" for y in range(2015, 2033)}, "employment_income": {y: 43000 for y in range(2015, 2033)}}}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"]}}}, reform=ref)
        o[k] = [round(100 * float(s.calculate("student_loan_interest_rate", y)[0]), 3) for y in range(2015, 2033)]
    p = Simulation(situation={"people": {"p": {"age": {2026: 30}}}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"]}}}).tax_benefit_system.parameters
    o["H"] = [p(f"{y}-04-30").gov.hmrc.student_loans.interest_rates.plan_2.upper_threshold for y in range(2010, 2036)]
    o["L"] = [p(f"{y}-04-30").gov.hmrc.student_loans.thresholds.plan_2 for y in range(2010, 2036)]
    pickle.dump(o, open(out + ".opt", "wb"))
