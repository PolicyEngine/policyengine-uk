import numpy as np, pytest
from policyengine_uk import Simulation, Scenario
T = "discretionary_trust_payments"
V = ["legacy_means_test_deducted_income_tax", "rent_a_room_income_tax_after_reductions", "pension_credit_employment_income_tax", "pension_credit_self_employment_income_tax", "pension_credit_income", "pension_credit_earnings_disregard",
     "housing_benefit_net_earnings", "housing_benefit_applicable_income", "income_support_applicable_income", "council_tax_reduction_net_earnings", "council_tax_reduction_tax_deduction", "council_tax_reduction_applicable_income", "esa_income_mixed_age_limit"]
AREAS = [("ENGLAND", "MAIDSTONE"), ("ENGLAND", "NEWHAM"), ("ENGLAND", "WESTMINSTER"), ("ENGLAND", "OXFORD"), ("SCOTLAND", "GLASGOW_CITY"), ("WALES", "CARDIFF"), ("NORTHERN_IRELAND", "BELFAST")]

def draw(n, seed, capital=False, uc=False, supplied=False):
    r = np.random.default_rng(seed); c = lambda *x: float(r.choice(x)); out = []
    for i in range(n):
        country, area = AREAS[i % 7]; old = r.random() < .5
        def adult(age):
            p = {"age": age, "private_pension_income": c(0, 0, 3000, 11000, 14000.55)}
            if capital: p.update(property_income=c(0, 7000), savings_interest_income=c(0, 6000), dividend_income=c(0, 3000))
            else: p.update(employment_income=c(0, 0, 250, 9000, 15000.37), self_employment_income=c(0, 0, -3000, 800, 2000))
            if p.get("employment_income") and r.random() < .3: p["employment_income_tax_paid"] = round(p["employment_income"] * .06, 2)
            if capital and r.random() < .4:
                p.update(part_2_capital_income=c(1000, 5000), part_2_capital_value=c(9000, 12000), part_2_capital_income_disregarded=c(0, 500))
            if supplied and r.random() < 1: p["income_tax_before_winter_fuel_payment_charge"] = c(0, 500, 3000)
            return p
        people = [adult(76 if old else 40)]; people[0]["is_household_head"] = True
        couple = r.random() < .5
        if couple: people.append(adult(int(c(70, 60)) if old else 35))
        lodger = r.random() < .3
        out.append(dict(people=people, lodger=lodger, area=(country, area), pay=c(1650, 5500, 16500), who=int(r.integers(len(people))), uc=uc and bool(r.random() < .5)))
    return out

def sim(cases, year, paid, only=None, third=False, reform=None):
    s = {"people": {}, "benunits": {}, "households": {}}
    y = lambda d: {k: {year: v} for k, v in d.items()}
    for i, k in enumerate(cases):
        m = []
        for j, p in enumerate(k["people"]):
            p = dict(p)
            if paid and not third and j == k["who"] and (only is None or i in only): p[T] = k["pay"]
            s["people"][f"a{i}_{j}"] = y(p); m.append(f"a{i}_{j}")
        s["benunits"][f"u{i}"] = {"members": m, **y({"would_claim_uc": k["uc"], "would_claim_pc": False, "is_married": False})}
        q = {"age": 30, "employment_income": 9000., "is_household_head": False, "rent_paid_as_lodger": 9500. if k["lodger"] else 0.}
        if paid and third: q[T] = k["pay"]
        s["people"][f"z{i}"] = y(q); s["benunits"][f"v{i}"] = {"members": [f"z{i}"], **y({"would_claim_uc": False})}
        s["households"][f"h{i}"] = {"members": m + [f"z{i}"], **y({"country": k["area"][0], "local_authority": k["area"][1], "council_tax": 2000., "savings": 0.})}
    return Simulation(situation=s, scenario=reform) if reform else Simulation(situation=s)

def compare(title, cases, year, a, b, own_only=False):
    out = []; bad = 0
    for v in V:
        x, z = (np.asarray(q.calculate(v, year), float) for q in (a, b))
        ent = a.tax_benefit_system.variables[v].entity.key
        idx = []
        for i, k in enumerate(cases): idx += [i] * (len(k["people"]) + 1 if ent == "person" else 2)
        d = np.flatnonzero(~np.isclose(x, z, atol=.06, rtol=1e-5, equal_nan=True))
        if len(d):
            bad += len(d); j = d[np.argmax(np.abs(x - z)[d])]
            out.append(f"  {v}: {len(d)}/{len(x)} worst {x[j]:.2f} vs {z[j]:.2f} {cases[idx[j]]}")
    return [f"## {title} {year}: {bad} moves"] + out[:5]

REFORM = {"gov.hmrc.income_tax.rates.trust": {"2024-01-01.2030-12-31": .5}, "gov.hmrc.income_tax.rates.uk[0].rate": {"2024-01-01.2030-12-31": .25}, "gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2024-01-01.2030-12-31": 9000}}
@pytest.mark.parametrize("job", ["earn2016", "earn2019", "earn2022", "earn2024", "earn2026", "earn2027", "earn2030", "capital2018", "capital2026", "capital2027", "third2026", "neigh2026", "supplied2026", "reform2026", "uc2021", "uc2026"])
def test_c(job):
    kind, year = job[:-4], int(job[-4:]); n = 210
    cases = draw(n, year + len(kind), capital=kind == "capital", uc=kind == "uc", supplied=kind == "supplied")
    ref = Scenario(parameter_changes=REFORM) if kind == "reform" else None
    a, b = sim(cases, year, True, third=kind == "third", reform=ref), sim(cases, year, False, reform=ref)
    o = compare(kind, cases, year, a, b)
    if kind == "neigh":
        only = set(range(0, n, 3)); a = sim(cases, year, True, only); o = []
        for v in V + ["income_tax", "household_net_income", "universal_credit", "council_tax_reduction", "housing_benefit", "pension_credit"]:
            x, z = (np.asarray(q.calculate(v, year), float) for q in (a, b)); ent = a.tax_benefit_system.variables[v].entity.key
            idx = []
            for i, k in enumerate(cases): idx += [i] * ({"person": len(k["people"]) + 1, "benunit": 2, "household": 1}[ent])
            others = np.array([i not in only for i in idx]); o.append(f"  {v}: other households differing {(x[others] != z[others]).sum()} of {others.sum()} max {np.abs(x[others]-z[others]).max():.6f}")
    pytest.fail(f"JOB {job}\n" + "\n".join(o), pytrace=False)
