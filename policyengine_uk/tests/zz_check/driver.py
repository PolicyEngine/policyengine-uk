import sys, pickle, warnings, random
warnings.filterwarnings("ignore")
import numpy as np
root, year, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
sys.path.insert(0, root)
import policyengine_uk
assert policyengine_uk.__file__.startswith(root)
from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils.student_loan_interest import plan_2_interest_income

L = {2015: 21000, 2016: 21000, 2017: 21000, 2018: 25000, 2019: 25725, 2020: 26575, 2021: 27295, 2022: 27295, 2023: 27295, 2024: 27295, 2025: 28470, 2026: 29385, 2027: 29385, 2028: 29385, 2029: 29385}.get(year, 30265)
HS = [41000, 45000, 46305, 47835, 49130, 51245, 52885, 54465]
r = random.Random(86000 + year)
people, bus, hhs, kind, simple = {}, {}, {}, [], []
R4 = ["LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
K = ["edge", "single", "couple_both", "couple_mixed", "couple_kids", "lone_parent", "two_families", "grown_child", "loss", "pensioner", "savings", "on_course", "self_emp", "mixed_income", "part_year_benefit"]
def pay():
    c = r.random()
    if c < .15: return float(r.choice([0, L, L, L + 1, *HS])) + r.choice([-.01, 0, .01, 1])
    if c < .8: return round(r.uniform(L - 2000, 57000), 2)
    return round(r.uniform(0, 180000), 2)
def add(n, k, s=False, **kw):
    kw.setdefault("age", r.randint(23, 60)); kw.setdefault("student_loan_plan", "PLAN_2" if r.random() < .7 else r.choice(["NONE", "PLAN_1", "PLAN_4", "PLAN_5", "POSTGRADUATE"]))
    if r.random() < .3: kw["student_loan_balance"] = r.choice([100, 1200, 60000])
    for q in [q for q, v in kw.items() if q.endswith("income") and isinstance(v, float) and v < 0]: kw[q] = 0.
    people[n] = kw; kind.append(k); simple.append(kw.get("employment_income", -1.) if s else -1.); return n
for i in range(675):
    k = K[i % 15]; a = f"a{i}"; units = [[a]]
    if k == "edge": add(a, k, True, student_loan_plan="PLAN_2", employment_income=float(r.choice([L, *HS])) + r.choice([-.01, 0, .01]))
    elif k in ("single",): add(a, k, True, employment_income=pay())
    elif k == "couple_both": add(a, k, True, employment_income=pay(), student_loan_plan="PLAN_2"); units[0].append(add(f"b{i}", k, True, employment_income=pay(), student_loan_plan="PLAN_2"))
    elif k in ("couple_mixed", "couple_kids", "two_families"): add(a, k, True, employment_income=pay()); units[0].append(add(f"b{i}", k, True, employment_income=pay()))
    elif k == "lone_parent": add(a, k, True, employment_income=pay())
    elif k == "grown_child": add(a, k, True, age=57, employment_income=pay())
    elif k == "loss": add(a, k, employment_income=pay(), self_employment_income=0., trading_loss=float(r.choice([500, 6000, 40000])))
    elif k == "pensioner": add(a, k, age=r.randint(68, 82), private_pension_income=pay(), state_pension_reported=8000.)
    elif k == "savings": add(a, k, employment_income=pay(), savings_interest_income=float(r.choice([300, 1999, 2001, 12000])), dividend_income=float(r.choice([0, 700, 9000])))
    elif k == "on_course": add(a, k, True, age=r.randint(19, 40), employment_income=pay(), current_education="TERTIARY", student_loan_plan="PLAN_2")
    elif k == "self_emp": add(a, k, self_employment_income=pay())
    elif k == "mixed_income": add(a, k, employment_income=round(pay() / 2, 2), self_employment_income=round(pay() / 2, 2), property_income=float(r.choice([0, 1500, 9000])), gift_aid=float(r.choice([0, 400])), personal_pension_contributions=float(r.choice([0, 2400])))
    else: add(a, k, employment_income=round(pay() / 3, 2), esa_contrib_reported=2000.)
    if k in ("couple_kids", "lone_parent"):
        for c in range(r.randint(1, 3)): units[0].append(add(f"c{i}_{c}", k, age=r.randint(0, 17), student_loan_plan="NONE"))
    if k == "two_families": units.append([add(f"d{i}", k, True, employment_income=pay())])
    if k == "grown_child": units.append([add(f"g{i}", k, True, age=23, employment_income=pay(), student_loan_plan="PLAN_2")])
    m = []
    for u, x in enumerate(units): bus[f"u{i}_{u}"] = {"members": x, "would_claim_uc": r.random() < .8}; m += x
    hhs[f"h{i}"] = {"members": m, "region": r.choice(R4), "rent": r.choice([0, 8000]), "council_tax": 1400}
def wrap(d): return {k: {x: (v if x == "members" else {year: v}) for x, v in e.items()} for k, e in d.items()}
sim = Simulation(situation={"people": wrap(people), "benunits": wrap(bus), "households": wrap(hhs)})
res = {}
for n in (sorted(sim.tax_benefit_system.variables) if year <= 2030 else ["plan_2_interest_rate", "student_loan_interest_rate"]):
    try: v = np.asarray(sim.calculate(n, year)); res[n] = v if v.dtype.kind in "fiub" else v.astype(str)
    except Exception as e: res[n] = type(e).__name__
got = {}
class V:
    def __call__(s, *a): return sim.persons(*a)
from policyengine_core import periods
from policyengine_uk.variables.gov.hmrc.student_loans import plan_2_interest_rate as mod
keep = mod.plan_2_interest_income
def spy(*a):
    got["inc"] = np.asarray(keep(*a), dtype=float); return got["inc"]
mod.plan_2_interest_income = spy
s2 = Simulation(situation={"people": wrap(people), "benunits": wrap(bus), "households": wrap(hhs)})
s2.calculate("plan_2_interest_rate", year)
src = "spy"
if "inc" not in got:  # the package loads its variables a second time: call the function with the simulation's own people
    src = "direct"; p = s2.persons
    got["inc"] = np.asarray(keep(p, periods.period(year), s2.tax_benefit_system.parameters), dtype=float)
pickle.dump(dict(res=res, kind=np.array(kind), simple=np.array(simple), plan=np.array([p["student_loan_plan"] for p in people.values()]), inc=got["inc"], homes=len(hhs), src=src), open(out, "wb"))
