import sys, pickle, warnings, random
warnings.filterwarnings("ignore")
import numpy as np
root, year, mode, out = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
sys.path.insert(0, root)
import policyengine_uk
assert policyengine_uk.__file__.startswith(root), policyengine_uk.__file__
from policyengine_uk import Simulation
from policyengine_uk.system import system
KEY = "is_in_plan_2_course_period"
if mode == "grid":  # every income, one borrower each, for those the law calls "in the period" but nobody entered
    inc = list(range(0, 70001, 100)) + [21000, 41000, 45000, 25725, 46305, 26575, 47835, 27295, 49130, 28470, 51245, 29385, 52885, 30265, 54465]
    ppl = {f"p{i}": {"age": {year: 22}, "student_loan_plan": {year: "PLAN_2"}, "employment_income": {year: x}} for i, x in enumerate(inc)}
    g = {k: {"members": [k]} for k in ppl}
    r = {}
    for flag in ([False, True] if KEY in system.variables else [False]):
        if flag:
            for v in ppl.values(): v[KEY] = {year: True}
        r[flag] = 100 * np.asarray(Simulation(situation={"people": ppl, "benunits": g, "households": g}).calculate("student_loan_interest_rate", year), dtype=float)
    pickle.dump((inc, r), open(out, "wb")); sys.exit()
PLANS = ["PLAN_2"] * 5 + ["NONE", "PLAN_1", "PLAN_4", "PLAN_5", "POSTGRADUATE"]
KINDS = ["single", "couple", "couple_children", "lone_parent", "two_families", "grown_child", "loss", "pensioner", "savings", "student", "pension_saver", "benefits_in_kind"]
COUNTRIES = {"ENGLAND": "LONDON", "SCOTLAND": "SCOTLAND", "WALES": "WALES", "NORTHERN_IRELAND": "NORTHERN_IRELAND"}
r = random.Random(20261226)
people, bus, hhs, tag, entered = {}, {}, {}, [], []
for i in range(624):
    kind = KINDS[i % 12]; country = list(COUNTRIES)[(i // 12) % 4]
    pay = lambda: round(r.choice([r.uniform(0, 21000), r.uniform(21000, 60000), r.uniform(21000, 60000), r.uniform(60000, 160000), r.choice([0, 21000, 28470, 29385, 51245, 52885])]), 2)
    def person(name, **kw):
        kw.setdefault("age", r.randint(20, 58)); kw.setdefault("student_loan_plan", r.choice(PLANS))
        if r.random() < 0.3: kw["student_loan_balance"] = r.choice([300, 900, 5000, 45000])
        people[name] = kw; tag.append((kind, country)); entered.append(r.random() < 0.4); return name
    a = person(f"a{i}", employment_income=pay()); units = [[a]]
    if kind in ("couple", "couple_children", "two_families"): units[0].append(person(f"b{i}", employment_income=pay()))
    if kind in ("couple_children", "lone_parent"):
        for c in range(r.randint(1, 3)): units[0].append(person(f"c{i}_{c}", age=r.randint(0, 15), student_loan_plan="NONE"))
    if kind == "two_families": units.append([person(f"d{i}", employment_income=pay())])
    if kind == "grown_child": people[a]["age"] = 55; units.append([person(f"g{i}", age=21, employment_income=pay(), student_loan_plan="PLAN_2")])
    if kind == "loss": people[a].update(self_employment_income=round(r.uniform(20000, 60000), 2), property_income=1500, employment_income=round(r.uniform(0, 20000), 2), trading_loss=5000)
    if kind == "pensioner": people[a].update(age=r.randint(67, 80), employment_income=0, private_pension_income=pay(), state_pension_reported=9000)
    if kind == "savings": people[a].update(savings_interest_income=r.choice([500, 2000, 2500, 9000]), dividend_income=r.choice([0, 4000]))
    if kind == "student": people[a].update(age=20, employment_income=r.choice([0, 6000, 30000]), current_education="TERTIARY", student_loan_plan="PLAN_2")
    if kind == "pension_saver": people[a].update(employee_pension_contributions=2000, personal_pension_contributions=1500)
    if kind == "benefits_in_kind": people[a].update(benefits_in_kind=3000, gift_aid=300)
    names = []
    for u, m in enumerate(units):
        bus[f"u{i}_{u}"] = {"members": m, "would_claim_uc": r.random() < 0.8, "would_claim_child_benefit": True}; names += m
    hhs[f"h{i}"] = {"members": names, "region": COUNTRIES[country], "rent": r.choice([0, 7200, 12000]), "council_tax": 1500}
if mode == "entered":
    for p, e in zip(people.values(), entered):
        if e: p[KEY] = True
def wrap(d):
    return {k: {x: (v if x == "members" else {year: v}) for x, v in e.items() if x == "members" or x in system.variables} for k, e in d.items()}
sim = Simulation(situation={"people": wrap(people), "benunits": wrap(bus), "households": wrap(hhs)})
res = {}
for name in sorted(sim.tax_benefit_system.variables):
    try: v = np.asarray(sim.calculate(name, year)); res[name] = v if v.dtype.kind in "fiub" else v.astype(str)
    except Exception as e: res[name] = f"{type(e).__name__}"
pickle.dump(dict(res=res, tag=tag, entered=np.array(entered), plan=np.array([str(p["student_loan_plan"]) for p in people.values()]), n=len(hhs)), open(out, "wb"))
