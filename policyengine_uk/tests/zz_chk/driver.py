import pickle, random, sys, warnings
warnings.filterwarnings("ignore")
import numpy as np
root, year, mode, out = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
sys.path.insert(0, root)
import policyengine_uk
assert policyengine_uk.__file__.startswith(root)
from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils.student_loan_interest import plan_2_interest_income
KEY = "is_in_plan_2_course_period"
LOW = {2015: 21000, 2016: 21000, 2017: 21000, 2018: 25000, 2019: 25725, 2020: 26575, 2021: 27295, 2022: 27295, 2023: 27295, 2024: 27295, 2025: 28470, 2026: 29385, 2027: 29385, 2028: 29385, 2029: 29385, 2030: 30265}
UP = {2015: 41000, 2016: 41000, 2017: 41000, 2018: 45000, 2019: 46305, 2020: 47835, 2021: 49130, 2022: 49130, 2023: 49130, 2024: 49130, 2025: 51245, 2026: 52885, 2027: 52885, 2028: 52885, 2029: 52885, 2030: 54465}
r = random.Random(90210 + 3717)
L, U = LOW[year], UP[year]
REG = ["LONDON", "NORTH_EAST", "SOUTH_WEST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
people, bus, hhs, tag, ent = {}, {}, {}, [], []
def money():
    # each draw uses the same amount of randomness every year
    a, b, c = r.random(), r.random(), r.randrange(10)
    if a < 0.25: return [0, 1, L - 0.01, L, L + 0.01, L + 1, U - 0.01, U, U + 0.01, U + 1][c]
    if a < 0.4: return round(b * L, 2)
    if a < 0.85: return round(L + b * (U - L) * 1.1, 2)
    return round(U + b * 120000, 2)
def add(kind, reg, name, **kw):
    kw.setdefault("age", r.randint(19, 62)); q = r.random(); k = r.choice(["NONE", "PLAN_1", "PLAN_4", "PLAN_5", "POSTGRADUATE"])
    kw.setdefault("student_loan_plan", "PLAN_2" if q < 0.6 else k)
    people[name] = kw; tag.append((kind, reg)); ent.append(r.random() < 0.5); return name
KINDS = ["alone", "married", "cohabiting_children", "lone_parent", "three_families", "adult_child", "trade", "trade_loss", "pensioner_pair", "saver", "landlord", "disabled", "student_grant", "salary_sacrifice", "director_dividends"]
for i in range(660):
    kind, reg = KINDS[i % 15], REG[(i // 15) % 6]
    A = lambda n, **kw: add(kind, reg, f"{n}{i}", **kw)
    units = [[A("a", employment_income=money())]]; p = people[f"a{i}"]; extra = {}
    if kind == "married": units[0].append(A("b", employment_income=money())); extra["is_married"] = True
    if kind == "cohabiting_children": units[0] += [A("b", self_employment_income=money()), A("c", age=r.randint(0, 9), student_loan_plan="NONE"), A("d", age=r.randint(10, 17), student_loan_plan="NONE")]
    if kind == "lone_parent": units[0].append(A("c", age=r.randint(0, 15), student_loan_plan="NONE"))
    if kind == "three_families": units += [[A("e", employment_income=money())], [A("f", employment_income=money()), A("g", employment_income=0)]]
    if kind == "adult_child": p["age"] = 57; units.append([A("g", age=22, employment_income=money(), student_loan_plan="PLAN_2")])
    if kind == "trade": p.update(self_employment_income=money(), employment_income=0)
    if kind == "trade_loss": p.update(trading_loss=round(r.uniform(100, 30000), 2), self_employment_income=0)
    if kind == "pensioner_pair": p.update(age=71, employment_income=0, private_pension_income=money(), state_pension_reported=8000); units[0].append(A("b", age=69, private_pension_income=money(), savings_interest_income=1999.99))
    if kind == "saver": p.update(savings_interest_income=r.choice([1, 500, 1999.99, 2000, 2000.01, 12000]))
    if kind == "landlord": p.update(property_income=r.choice([900, 2000, 2001, 15000]))
    if kind == "disabled": p.update(pip_dl_category="ENHANCED", is_disabled_for_benefits=True, esa_contrib_reported=3000)
    if kind == "student_grant": p.update(age=20, current_education="TERTIARY", student_loan_plan="PLAN_2")
    if kind == "salary_sacrifice": p.update(pension_contributions_via_salary_sacrifice=2500, gift_aid=200, employee_pension_contributions=1000)
    if kind == "director_dividends": p.update(dividend_income=money(), benefits_in_kind=2500)
    names = []
    for u, m in enumerate(units):
        bus[f"u{i}_{u}"] = dict(members=m, would_claim_uc=r.random() < 0.7, would_claim_child_benefit=True, **extra); names += m
    hhs[f"h{i}"] = dict(members=names, region=reg, rent=r.choice([0, 5000, 9600, 18000]), council_tax=1400)
if mode == "entered":
    for q, e in zip(people.values(), ent): q[KEY] = e
wrap = lambda d: {k: {x: (v if x == "members" else {year: v}) for x, v in e.items() if x == "members" or x in system.variables} for k, e in d.items()}
unknown = sorted({x for d in (people, bus, hhs) for e in d.values() for x in e if x != "members" and x not in system.variables})
sim = Simulation(situation={"people": wrap(people), "benunits": wrap(bus), "households": wrap(hhs)})
res = {}
for name in sorted(sim.tax_benefit_system.variables):
    try: v = np.asarray(sim.calculate(name, year)); res[name] = v if v.dtype.kind in "fiub" else v.astype(str)
    except Exception as e: res[name] = type(e).__name__
from policyengine_core.periods import period
income = np.asarray(plan_2_interest_income(sim.populations["person"], period(year), sim.tax_benefit_system.parameters), dtype=float)
g = sim.tax_benefit_system.parameters.gov.economic_assumptions.yoy_growth.obr.rpi
pickle.dump(dict(res=res, tag=tag, ent=np.array(ent), plan=np.array([str(p["student_loan_plan"]) for p in people.values()]), n=len(hhs), income=income, rpi={y: float(g(f"{y}-01-01")) for y in range(2027, 2031)}, unknown=unknown), open(out, "wb"))
