from policyengine_uk.tests.crj.test_crj_probe import *
del test_main
def one(Y, *people):
    P = {f"p{i}": {k: {Y: v} for k, v in ({"age": 35} | {k: v for k, v in p.items() if k not in H}).items()} for i, p in enumerate(people)}
    g = lambda keys: {f"p{i}": {"members": [f"p{i}"]} | {k: {Y: v} for k, v in p.items() if k in keys} for i, p in enumerate(people)}
    return {"people": P, "benunits": g(B), "households": g(H - B)}
B = {"would_claim_pc", "would_claim_uc", "claims_all_entitled_benefits", "uc_assessable_capital"}
H = B | {"region", "local_authority", "council_tax", "savings"}
def show(rec, label, Y, ref, names, *people):
    for m in (True, False):
        o = run(Y, ref, names, main=m, sit=one(Y, *people))
        note(rec, f"F {label} {'main' if m else 'fix '} " + "; ".join(f"{n} {[round(float(x), 2) for x in o[n]]}" for n in names))
def test_gifts(record_property):
    pp = [dict(employment_income=e, gift_aid=g, region=r) for e in (30_000, 60_000, 120_000) for g in (0, 800) for r in ("LONDON", "SCOTLAND")]
    for r in (1, 1.2): show(record_property, f"gift br{r} (30k 60k 120k) x (0 800) x (LON SCO)", 2026, {BR: r}, ["income_tax"], *pp)
def couple(Y, region, la, profit):
    P = {"old": {"age": {Y: 72}, "state_pension_reported": {Y: 5_000}, "would_claim_marriage_allowance": {Y: False}}, "young": {"age": {Y: 58}, "self_employment_income": {Y: profit}, "would_claim_marriage_allowance": {Y: False}}}
    m = {"members": ["old", "young"]}
    return {"people": P, "benunits": {"b": m | {"is_married": {Y: True}, "would_claim_pc": {Y: True}, "would_claim_uc": {Y: False}, "claims_all_entitled_benefits": {Y: True}}}, "households": {"h": m | {"region": {Y: region}, "local_authority": {Y: la}, "council_tax": {Y: 2_000}}}}
def test_ni_users(record_property):
    n = ["pension_credit_self_employment_deductions", "council_tax_reduction_scotland_self_employment_deductions", "pension_credit", "council_tax_reduction"]
    for Y, region, la, p in ((2018, "LONDON", "MERTON", 6_000), (2018, "LONDON", "MERTON", 14_000), (2018, "SCOTLAND", "GLASGOW_CITY", 14_000), (2018, "SCOTLAND", "GLASGOW_CITY", 6_000), (2018, "SOUTH_EAST", "MAIDSTONE", 14_000)):
        for m in (True, False):
            o = run(Y, {UPL: 0}, n, main=m, sit=couple(Y, region, la, p))
            note(record_property, f"F couple {Y} {region} {p} {'main' if m else 'fix '} " + "; ".join(f"{k[-28:]} {o[k].round(2).tolist()}" for k in n))
def test_steps_fig(record_property):
    for st in (0, -250):
        show(record_property, f"step{st} uc 0/6000.01/7000", 2026, dict.fromkeys(STEPS, st), ["uc_tariff_income", "universal_credit"], *[dict(would_claim_uc=True, savings=0, uc_assessable_capital=c) for c in (0, 6_000.01, 7_000)])
    show(record_property, "oxford", 2026, dict.fromkeys(STEPS, 0), ["council_tax_reduction"], dict(would_claim_uc=False, claims_all_entitled_benefits=True, region="SOUTH_EAST", local_authority="OXFORD", council_tax=2_000))
def test_small_profit_2023(record_property):
    show(record_property, "2023 both nil, pay 5k profits 10k/30k", 2023, {UEL: 0, UPL: 0}, ["ni_class_1_employee", "ni_class_2", "ni_class_4", "ni_class_4_maximum"], dict(employment_income=15_000, self_employment_income=10_000), dict(employment_income=15_000, self_employment_income=30_000))
