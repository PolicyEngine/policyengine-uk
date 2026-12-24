import hashlib, numpy as np, pytest
from policyengine_uk import Simulation

NEW = {"discretionary_trust_payments", "discretionary_trust_payments_received", "discretionary_trust_tax_credit", "discretionary_trust_income", "discretionary_trust_income_tax"}
KEEP = ("gov/", "household/income")

def build(year, n=140):
    rng = np.random.default_rng(year)
    s = {"people": {}, "benunits": {}, "households": {}}
    c = lambda *x: float(rng.choice(x))
    def person(age):
        p = {"age": age, "private_pension_income": c(0, 0, 3000, 10000, 14000.55, 30000), "employment_income": c(0, 0, 250, 9000, 12570, 20000.37, 50270, 105000),
             "self_employment_income": c(0, 0, 0, -3000, 800, 2000, 25000), "savings_interest_income": c(0, 0, 500, 6000), "dividend_income": c(0, 0, 0, 4000),
             "property_income": c(0, 0, 0, 7000), "other_investment_income": c(0, 0, 0, 900), "miscellaneous_income": c(0, 0, 0, 1500), "pension_contributions_via_salary_sacrifice": 0,
             "employee_pension_contributions": c(0, 0, 600), "gift_aid": c(0, 0, 0, 100), "attendance_allowance": c(0, 0, 3000) if age > 65 else 0}
        if p["employment_income"] and rng.random() < .3: p["employment_income_tax_paid"] = float(round(p["employment_income"] * .1, 2))
        if rng.random() < .1: p.update(part_2_capital_income=1000., part_2_capital_value=12000.)
        return p
    for i in range(n):
        country, area = [("ENGLAND", "MAIDSTONE"), ("ENGLAND", "NEWHAM"), ("ENGLAND", "OXFORD"), ("SCOTLAND", "GLASGOW_CITY"), ("WALES", "CARDIFF"), ("NORTHERN_IRELAND", "BELFAST")][i % 6]
        old = rng.random() < .4; m = [f"a{i}"]; s["people"][f"a{i}"] = person(75 if old else 40)
        if rng.random() < .5: m.append(f"b{i}"); s["people"][f"b{i}"] = person(72 if old else 33)
        if not old and rng.random() < .5: m.append(f"k{i}"); s["people"][f"k{i}"] = {"age": 4}
        members = list(m)
        s["benunits"][f"u{i}"] = {"members": m, "would_claim_uc": bool(rng.random() < .5), "would_claim_pc": bool(rng.random() < .6), "would_claim_child_benefit": True, "is_married": len(m) > 1 and bool(rng.random() < .7)}
        if rng.random() < .3:
            s["people"][f"l{i}"] = {"age": 30, "employment_income": c(0, 15000), "rent_paid_as_lodger": 9500., "is_household_head": False}
            s["benunits"][f"v{i}"] = {"members": [f"l{i}"], "would_claim_uc": False}; members.append(f"l{i}")
        s["households"][f"h{i}"] = {"members": members, "country": country, "local_authority": area, "council_tax": 2000., "savings": c(0, 0, 7000)}
    for g in s.values():
        for k, v in g.items(): g[k] = {a: (b if a == "members" else {year: b}) for a, b in v.items()}
    return Simulation(situation=s)

@pytest.mark.parametrize("year", [2015, 2016, 2018, 2020, 2021, 2023, 2024, 2025, 2026, 2027, 2028, 2030])
def test_digest(year):
    s = build(year); h = hashlib.sha256(); n = bad = 0; groups = {}
    for name, v in sorted(s.tax_benefit_system.variables.items()):
        if name in NEW or v.definition_period != "year" or v.value_type not in (float, int, bool): continue
        f = str(getattr(v, "__module__", "")) or ""
        try: x = np.asarray(s.calculate(name, year))
        except Exception: bad += 1; continue
        b = np.nan_to_num(x.astype(np.float64), nan=-9.9e9).tobytes(); h.update(name.encode() + b); n += 1
        groups.setdefault(name[0], hashlib.sha256()).update(name.encode() + b)
    net = float(np.asarray(s.calculate("household_net_income", year), float).sum())
    pytest.fail(f"DIGEST {year} n={n} bad={bad} net={net:.2f} {h.hexdigest()[:20]} " + " ".join(f"{k}{g.hexdigest()[:5]}" for k, g in sorted(groups.items())), pytrace=False)
