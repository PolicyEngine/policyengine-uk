"""Throwaway table: another home's entry of each calculated amount."""
import numpy as np, pytest
from policyengine_uk import Simulation, CountryTaxBenefitSystem
PAY = "low_earners_pension_payment"; Y = 2025
CASES = [  # region, people, families
    ("LONDON", [dict(employment_income=30000, employee_pension_contributions=600)]),
    ("LONDON", [dict(employment_income=60000, employee_pension_contributions=50000)]),
    ("LONDON", [dict(employment_income=13000, employee_pension_contributions=600)]),
    ("LONDON", [dict(employment_income=5000, employee_pension_contributions=5000, private_pension_income=40000)]),
    ("LONDON", [dict(employment_income=12570, employee_pension_contributions=12570, property_income=30000)]),
    ("LONDON", [dict(employment_income=50270, employee_pension_contributions=37700)]),
    ("LONDON", [dict(employment_income=51270, employee_pension_contributions=1000, personal_pension_contributions=2000, savings_interest_income=4000)]),
    ("LONDON", [dict(employment_income=20000, employee_pension_contributions=20000, dividend_income=60000)]),
    ("LONDON", [dict(employment_income=20000, employee_pension_contributions=20000, savings_interest_income=40000)]),
    ("LONDON", [dict(employment_income=65000, employee_pension_contributions=60000), dict(age=5), dict(age=3)]),
    ("LONDON", [dict(employment_income=75000, employee_pension_contributions=10000), dict(age=5), dict(age=3)]),
    ("LONDON", [dict(employment_income=12000, employee_pension_contributions=0), dict(employment_income=14000, employee_pension_contributions=600)]),
    ("LONDON", [dict(employment_income=30000, employee_pension_contributions=600, self_employment_income=-5000)]),
    ("WALES", [dict(employment_income=60000, employee_pension_contributions=50000)]),
    ("SCOTLAND", [dict(employment_income=40000, employee_pension_contributions=600)]),
    ("SCOTLAND", [dict(employment_income=60000, employee_pension_contributions=50000)]),
]
FIRST = np.cumsum([0] + [len(c[1]) for c in CASES])
def build(entry=None):
    people, ben, hh = {}, {}, {}; k = 0
    for i, (region, ps) in enumerate(CASES + [("LONDON", [dict(employment_income=20000)])]):
        m = []
        for q in ps:
            n = f"p{k}"; k += 1; m.append(n)
            people[n] = {a: {Y: b} for a, b in {"age": 40, **q}.items()}
        ben[f"b{i}"] = dict(members=m); hh[f"h{i}"] = dict(members=m, region={Y: region})
    if entry:
        name, value, ent = entry
        (people[n] if ent == "person" else ben[f"b{i}"] if ent == "benunit" else hh[f"h{i}"])[name] = {Y: value}
    return Simulation(situation=dict(people=people, benunits=ben, households=hh))
def names():
    v = CountryTaxBenefitSystem().variables; out = []
    for n, x in sorted(v.items()):
        mod = type(x).__module__
        if n == PAY or not (x.formulas or getattr(x, "adds", None)): continue
        if not ("hmrc" in str(getattr(x, "baseline_variable", "")) or "hmrc" in mod or "income" in n or "pension" in n or "tax" in n or "allowance" in n): continue
        if x.value_type not in (float, int, bool) or str(x.definition_period) != "year": continue
        out.append((n, True if x.value_type is bool else 20000, x.entity.key, "for everyone" in (x.documentation or "")))
    return out
@pytest.mark.parametrize("part", range(4))
def test_part(part):
    base = build().calculate(PAY, Y); out = []; errs = []; ns = names(); mine = ns[part::4]; doc = []
    out.append(f"part {part}: {len(mine)} of {len(ns)}; base " + " ".join(f"{base[FIRST[i] + j]:.0f}" for i, c in enumerate(CASES) for j, q in enumerate(c[1]) if q.get("employee_pension_contributions")))
    for n, val, ent, has in mine:
        try: a = build((n, val, ent)).calculate(PAY, Y)
        except Exception as e: errs.append(f"{n}:{type(e).__name__}"); continue
        far = np.abs(a - base) > np.abs(base) + .05
        if far.any():
            line = f"{n} [{ent[0]}]{'(text)' if has else ''}: " + ", ".join(f"home{int(np.searchsorted(FIRST, i, 'right') - 1)} {base[i]:.0f}->{a[i]:.0f}" for i in np.flatnonzero(far)[:6])
            (doc if has else out).append(line)
    pytest.fail("\n".join(out + ["with the text: " + "; ".join(doc)[:1200], "errors: " + " ".join(errs)[:400]]))
