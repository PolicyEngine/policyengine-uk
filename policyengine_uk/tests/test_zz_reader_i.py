import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.simulation import CountryTaxBenefitSystem
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def fam(fams, year, **kw):
    known = set(CountryTaxBenefitSystem().variables)
    P, B, H = {}, {}, {}
    for f, (area, bill, ppl) in fams.items():
        for n, d in ppl.items():
            P[f + n] = {k: {year: v} for k, v in d.items() if k in known}
        B[f] = {"members": [f + n for n in ppl], "would_claim_uc": {year: False}, "would_claim_council_tax_reduction": {year: True}}
        H[f] = {"members": [f + n for n in ppl], "region": {year: "LONDON"}, "local_authority": {year: area}, "council_tax": {year: bill}}
    return Simulation(situation=dict(people=P, benunits=B, households=H), **kw)
def test_t():
    W, S = "uc_limited_capability_for_work", "esa_includes_support_component"
    one = dict(age=40, private_pension_income=8000, esa_contrib=4000)
    cpl = lambda **k: dict(w=dict(age=45, employment_income=12000, weekly_hours=20, **k), p=dict(age=45, esa_contrib=4000))
    dis = dict(age=40, is_disabled_for_benefits=True, private_pension_income=9000, **{W: True})
    pw = lambda h, y: (dict(a=dict(age=45, is_council_tax_reduction_applicant=True, esa_contrib=4000), w=dict(age=45, is_disabled_for_benefits=True, pip_dl_category="STANDARD", employment_income=14000, weekly_hours=h)), y)
    dw = lambda e: dict(a=dict(age=45, is_council_tax_reduction_applicant=True, is_disabled_for_benefits=True, pip_dl_category="STANDARD"), w=dict(age=45, esa_contrib=4000, employment_income=e, weekly_hours=20))
    C = "CAMDEN"
    cases = [
     ("single", "MERTON", 1500, dict(a=one), 2026), ("single neg", "MERTON", 1500, dict(a=dict(one, **{W: False})), 2026),
     ("single work", "MERTON", 1500, dict(a=dict(one, **{W: True})), 2026), ("single assess", "MERTON", 1500, dict(a=dict(one, **{S: False})), 2026),
     ("couple", "MERTON", 1500, cpl(), 2026), ("couple neg", "KINGSTON_UPON_THAMES", 1500, cpl(**{W: False}), 2026), ("couple workerS=F", "MERTON", 1500, cpl(**{S: False}), 2026),
     ("dis lcw", "MERTON", 1500, dict(a=dis), 2026), ("dis lcw past", "MERTON", 1500, dict(a=dict(dis, had_main_phase_esa_claim=True)), 2026),
     ("pw20", "MERTON", 1500, *pw(20, 2026)), ("pw20N", "NEWHAM", 1500, *pw(20, 2026)), ("pw20N23", "NEWHAM", 1500, *pw(20, 2023)), ("pw30", "MERTON", 1500, *pw(30, 2026)),
     ("newham worker", "NEWHAM", 3000, dict(a=dict(age=40, employment_income=12000, weekly_hours=16, had_main_phase_esa_claim=True, uc_limited_capability_for_work=True, uc_limited_capability_for_WRA=True)), 2026),
     ("s2030", "MERTON", 1500, dict(a=one), 2030), ("s2030w", "MERTON", 1500, dict(a=dict(one, **{W: True})), 2030), ("c2030", "MERTON", 1500, cpl(), 2030),
     ("d2029", "MERTON", 1500, dict(a=dict(age=62, is_disabled_for_benefits=True, esa_contrib=4000, private_pension_income=6000, **{W: True})), 2029),
     ("s2030K", "KINGSTON_UPON_THAMES", 1500, dict(a=one), 2030), ("s2030N", "NEWHAM", 1500, dict(a=one), 2030),
     ("old fault 14000", "MERTON", 1500, dw(14000), 2026), ("old fault 16000", "MERTON", 1500, dw(16000), 2026), ("old fault wrk disabled", "MERTON", 1500, dict(a=dw(14000)["a"], w=dict(dw(14000)["w"], is_disabled_for_benefits=True)), 2026),
     ("carer+esa", "MERTON", 1500, dict(a=dict(age=45, esa_contrib=4000, private_pension_income=6000), p=dict(age=44, carers_allowance=4000)), 2026),
     ("mixed age", "MERTON", 1500, dict(a=dict(age=70, state_pension=9000), p=dict(age=60, esa_contrib=4000)), 2026),
     ("esa income 2025", "MERTON", 1500, dict(a=dict(age=40, esa_contrib=300)), 2025),
    ]
    out = []
    for n, a, b, ppl, y in cases:
        s = fam({"f": (a, b, ppl)}, y)
        out.append(f"T {n:24s} {y} award {s.calculate('simulated_council_tax_reduction_benunit', y)[0]:9.2f} amount {s.calculate('council_tax_reduction_applicable_amount', y)[0]:9.2f} disregard {s.calculate('council_tax_reduction_working_age_earnings_disregard', y)[0]:8.2f}")
    for n, x, m in (("camden W", {W: True}, {}), ("camden S=F", {S: False}, {}), ("camden S=F, merton S=T", {S: False}, {S: True})):
        s = fam({"f": ("MERTON", 1500, dict(a=dict(one, **m))), "g": (C, 1500, dict(a=dict(age=40, **x)))}, 2026)
        out.append(f"T {n:24s} award {s.calculate('simulated_council_tax_reduction_benunit', 2026)[0]:9.2f}")
    for ref in ({"gov.hmrc.income_tax.rates.uk[0].rate": {"2026-01-01.2026-12-31": 0.25}}, {"gov.dwp.housing_benefit.allowances.single.older": {"2026-01-01.2026-12-31": 100}}):
        s = fam({"f": ("MERTON", 1500, dict(a=dict(one, **{W: True})))}, 2026, reform=ref)
        out.append(f"T reform {list(ref)[0][-22:]} award {s.calculate('simulated_council_tax_reduction_benunit', 2026)[0]:9.2f}")
    pytest.fail("\n".join(out), pytrace=False)
