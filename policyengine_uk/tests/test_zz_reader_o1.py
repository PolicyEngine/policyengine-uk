import random
IN = ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES"]
OUT = [("CAMDEN","LONDON","ENGLAND"),("BIRMINGHAM","WEST_MIDLANDS","ENGLAND"),("CARDIFF","WALES","WALES"),("GLASGOW_CITY","SCOTLAND","SCOTLAND"),("BELFAST","NORTHERN_IRELAND","NORTHERN_IRELAND")]
def adult(r, mode):
    p = {"age": r.choice([19, 23, 24, 25, 33, 45, 58, 64, 70])}
    if r.random() < .55: p["employment_income"] = r.choice([-400, 1000, 5200, 9500, 12000, 14000, 21000]); p["weekly_hours"] = r.choice([4, 15.9, 16, 20, 29, 30, 38])
    if r.random() < .4: p["private_pension_income"] = r.choice([0, 3000, 6000, 8000, 11000])
    if r.random() < .5: p["esa_contrib"] = r.choice([0, 0.5, 4000, 6900])
    if r.random() < .3: p["is_disabled_for_benefits"] = True; p["pip_dl_category"] = r.choice(["STANDARD", "ENHANCED", "NONE"])
    if r.random() < .1: p["self_employment_income"] = r.choice([-2000, 3000])
    if mode == "typed":
        p["uc_limited_capability_for_work"] = r.random() < .5
        p["uc_limited_capability_for_WRA"] = p["uc_limited_capability_for_work"] and r.random() < .5
        p["esa_includes_support_component"] = p["uc_limited_capability_for_WRA"]
        p["had_main_phase_esa_claim"] = r.random() < .4
    return p
def homes(year, mode, n=150):
    r = random.Random(f"o1{year}{mode}"); H = []
    for i in range(n):
        if i % 5 < 4: area, reg, nat = IN[i % 3], "LONDON", "ENGLAND"
        else: area, reg, nat = OUT[(i // 5) % 5]
        fams = []
        for f in range(2 if i % 11 == 0 else 1):
            fam = [adult(r, mode) for _ in range(r.choice([1, 1, 2, 2]))]
            if f == 0 and len(fam) == 2 and r.random() < .5: fam[r.choice([0, 1])]["is_council_tax_reduction_applicant"] = True
            for c in range(r.choice([0, 0, 1, 2])):
                fam.append({"age": r.choice([3, 9, 15]), "childcare_expenses": r.choice([0, 0, 4000, 9000])})
            fams.append(fam)
        H.append(dict(area=area, region=reg, country=nat, fams=fams, ct=r.choice([1200, 1500, 3000]), uc=r.random() < .12))
    return H
import base64, json, zlib, hashlib
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.tax_benefit_system import CountryTaxBenefitSystem
def build(H, year):
    s = {"people": {}, "benunits": {}, "households": {}}
    known = Simulation(situation={"people": {"a": {"age": {year: 40}}}}).tax_benefit_system.variables
    for h, d in enumerate(H):
        mem = []
        for f, fam in enumerate(d["fams"]):
            names = [f"p{h}_{f}_{i}" for i in range(len(fam))]
            for n, p in zip(names, fam): s["people"][n] = {k: {year: v} for k, v in p.items() if k in known}
            s["benunits"][f"b{h}_{f}"] = {"members": names, "would_claim_uc": {year: d["uc"]}, "would_claim_council_tax_reduction": {year: True}}
            mem += names
        s["households"][f"h{h}"] = {"members": mem, "country": {year: d["country"]}, "region": {year: d["region"]}, "local_authority": {year: d["area"]}, "council_tax": {year: d["ct"]}}
    return Simulation(situation=s)
V = ["council_tax_reduction_applicable_amount","simulated_council_tax_reduction_benunit","council_tax_reduction_working_age_earnings_disregard","disability_premium","council_tax_reduction_enhanced_disability_premium","council_tax_reduction_working_age_has_universal_credit","council_tax_reduction_pensioner","council_tax_reduction_head_applies_alone"]
YEARS = [2015, 2019, 2022, 2023, 2024, 2025, 2026, 2028]
def dump(x, tag):
    b = base64.b64encode(zlib.compress(json.dumps(x, separators=(",", ":")).encode(), 9)).decode()
    return "\n".join(f"{tag}{i:03d}|{b[k:k+370]}" for i, k in enumerate(range(0, len(b), 370)))
def fam(area, people, y=2026, extra=None):
    d = [dict(area=area, region="LONDON", country="ENGLAND", fams=[people], ct=1500, uc=False)] + (extra or [])
    s = build(d, y)
    return [round(float(s.calculate(k, y)[0]), 2) for k in V[:3]]
def test_answers():
    L = []
    esa = {"age": 45, "esa_contrib": 4000}
    w = {"age": 45, "employment_income": 12000, "weekly_hours": 20}
    for area in IN:
        L.append(f"{area} couple worker 12,000 + ESA partner, nobody answers {fam(area, [w, esa])}")
        for a in ({"uc_limited_capability_for_work": False}, {"uc_limited_capability_for_WRA": False}, {"uc_limited_capability_for_work": True}, {"esa_includes_support_component": False}):
            L.append(f"   answer about the WORKER only {a}: {fam(area, [{**w, **a}, esa])}")
        L.append(f"   both answers True for the ESA partner {fam(area, [w, {**esa, 'uc_limited_capability_for_work': True, 'uc_limited_capability_for_WRA': True}])}")
        one = {"age": 40, "private_pension_income": 8000, "esa_contrib": 4000}
        other = [dict(area="CAMDEN", region="LONDON", country="ENGLAND", fams=[[{"age": 50, "uc_limited_capability_for_work": True}]], ct=1000, uc=True)]
        L.append(f"   single 8,000 pension ESA alone in the run {fam(area, [one])}; with a Camden stranger who has an answer {fam(area, [one], extra=other)}")
    for area in IN:
        for a in ({}, {"uc_limited_capability_for_work": False, "uc_limited_capability_for_WRA": False}):
            c = [{"age": 45, "employment_income": 16000, "weekly_hours": 30, "is_council_tax_reduction_applicant": True}, {**esa, **a}, {"age": 5, "childcare_expenses": 9000}]
            L.append(f"{area} childcare couple, ESA partner answers {a}: {fam(area, c)}")
    pytest.fail("\n".join(L))

def test_ways_to_say_it():
    one = {"age": 40, "private_pension_income": 8000, "esa_contrib": 4000}
    L = []
    for a in ({}, {"esa_includes_support_component": False}, {"esa_includes_support_component": False, "uc_limited_capability_for_work": True}, {"esa_includes_support_component": True, "uc_limited_capability_for_work": True}, {"uc_limited_capability_for_work": True}, {"uc_limited_capability_for_WRA": False}, {"uc_limited_capability_for_work": False, "uc_limited_capability_for_WRA": False}):
        L.append(f"{a}: {fam('MERTON', [{**one, **a}])}")
    pytest.fail(chr(10).join(L))
