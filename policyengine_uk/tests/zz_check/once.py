import sys, warnings
warnings.filterwarnings("ignore"); sys.path.insert(0, sys.argv[1])
from policyengine_uk import Simulation
def one(years, reform=None, **kw):
    p = {"age": {y: 38 for y in years}, "student_loan_plan": {y: "PLAN_2" for y in years}}
    p |= {k: {y: v for y in years} for k, v in kw.items()}
    return Simulation(situation={"people": {"p": p}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"]}}}, reform=reform)
def f(s, y):
    try: return round(100 * float(s.calculate("student_loan_interest_rate", y)[0]), 4)
    except Exception as e: return type(e).__name__ + ": " + str(e)[:60]
ys = range(2015, 2036)
s = one(ys, employment_income=43480.70); print("one sim, all years", [f(s, y) for y in reversed(ys)][::-1])
for y in (2010, 2012, 2013, 2014): print("early", y, f(one([y], employment_income=30000.), y), f(one([y], employment_income=15000.), y))
for y, p in ((2026, 43480.70), (2025, 43480.70), (2025, 49130.), (2026, 40000.), (2016, 41000.), (2018, 45000.), (2015, 60000.), (2015, 30000.), (2030, 43480.70)): print("house", y, p, f(one([y], employment_income=p), y))
U = "gov.hmrc.student_loans.interest_rates.plan_2.upper_threshold"
for ref in ({U: {"2015-01-01.2100-12-31": 60000}}, {U: {"2017": 60000}}, {U: {"2020-04-06.2021-04-05": 60000}}, {"gov.hmrc.student_loans.interest_rates.plan_2.additional_rate": {"2015-01-01.2100-12-31": .01}}, {"gov.economic_assumptions.yoy_growth.obr.rpi": {"2028": .1}}, {U: {"2029": 60000}}):
    s = one(ys, ref, employment_income=43000.); print("reform", ref, [f(s, y) for y in ys])
