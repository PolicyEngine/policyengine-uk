from policyengine_uk.tests.crj.test_crj_probe import *
del test_main
def one(Y, *people):
    P = {f"p{i}": {k: {Y: v} for k, v in ({"age": 35} | {k: v for k, v in p.items() if k not in H}).items()} for i, p in enumerate(people)}
    g = lambda keys: {f"p{i}": {"members": [f"p{i}"]} | {k: {Y: v} for k, v in p.items() if k in keys} for i, p in enumerate(people)}
    return {"people": P, "benunits": g(B), "households": g(H - B)}
B = {"would_claim_pc", "would_claim_uc", "claims_all_entitled_benefits", "housing_benefit_assessable_capital"}
H = B | {"region", "local_authority", "council_tax", "savings"}
def show(rec, label, Y, ref, names, *people):
    for m in (True, False):
        o = run(Y, ref, names, main=m, sit=one(Y, *people))
        note(rec, f"F {label} {'main' if m else 'fix '} " + "; ".join(f"{n} {[round(float(x), 2) for x in o[n]]}" for n in names))
def test_gifts(record_property):
    pp = [dict(employment_income=e, gift_aid=g, region=r) for e in (30_000, 60_000, 120_000) for g in (0, 800) for r in ("LONDON", "SCOTLAND")]
    for r in (1, 1.2): show(record_property, f"gift br{r} (30k 60k 120k) x (0 800) x (LON SCO)", 2026, {BR: r}, ["income_tax"], *pp)
def test_ni_users(record_property):
    pc = dict(age=70, self_employment_income=20_000, would_claim_pc=True, region="LONDON")
    show(record_property, "pc 70 profits 20k lower 0?", 2026, {UPL: 0}, ["pension_credit_self_employment_deductions", "pension_credit"], pc, pc | {"self_employment_income": 13_000})
    sc = dict(age=60, self_employment_income=20_000, region="SCOTLAND", local_authority="GLASGOW_CITY", council_tax=2_000, would_claim_uc=False, claims_all_entitled_benefits=True)
    show(record_property, "ctr scot", 2026, {UPL: 0}, ["council_tax_reduction_scotland_self_employment_deductions", "council_tax_reduction"], sc, sc | {"self_employment_income": 14_000})
def test_small_profit_2023(record_property):
    show(record_property, "2023 both nil, pay 5k profits 10k/30k", 2023, {UEL: 0, UPL: 0}, ["ni_class_1_employee", "ni_class_2", "ni_class_4", "ni_class_4_maximum"], dict(employment_income=15_000, self_employment_income=10_000), dict(employment_income=15_000, self_employment_income=30_000))
