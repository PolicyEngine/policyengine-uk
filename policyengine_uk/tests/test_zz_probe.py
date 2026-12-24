import pytest
from policyengine_uk import Simulation

V = ["partners_care_for_same_severely_disabled_person", "uc_carer_element", "universal_credit", "council_tax_reduction"]


def couple(year=2026, region="SCOTLAND", bar=True, elder=None, **y):
    young = {"age": 19, "care_hours": 35, "carers_allowance_reported": 4000, "is_barred_from_carer_support_payment_by_education": bar,
             "is_in_approved_training": True, "age_started_or_accepted_current_education_or_training": 19} | y
    old = {"age": 25, "care_hours": 35, "carers_allowance_reported": 4000} | (elder or {})
    f = lambda d: {k: {year: v} for k, v in d.items()}
    s = Simulation(situation={"people": {"y": f(young), "o": f(old)}, "benunits": {"u": {"members": ["y", "o"]}},
        "households": {"h": {"members": ["y", "o"], "region": {year: region}}}})
    return [round(float(s.calculate(v, year)[0]), 2) for v in V] + [round(float(x), 2) for x in s.calculate("carer_support_payment", year)]


def test_all():
    out = []
    want = lambda n, got, exp: out.append((n, got, exp)) if got != exp else None
    # The bar never changes anything here
    for n, kw in {
        "20 over limit": dict(age=20, employment_income=11000), "19 over limit": dict(employment_income=11000),
        "first penny": dict(employment_income=10608.52), "20": dict(age=20), "no claim": dict(would_claim_carers_allowance=False),
        "2024": dict(year=2024), "England": dict(region="LONDON"), "Wales 2025": dict(region="WALES", year=2025), "15": dict(age=15),
        "no reported award": dict(carers_allowance_reported=0, employment_income=11000),
    }.items():
        want(n, couple(bar=True, **kw), couple(bar=False, **kw))
    a = couple(age=20, employment_income=11000)
    want("report", a[:3] + a[4:], [1.0, 2512.08, 0.0, 0.0, 4495.40])
    want("report boundary", couple(employment_income=10608.52)[2], 185.63)
    want("limit", couple(employment_income=10608)[:2], [0.0, 5024.16])
    want("two awards", couple()[:3], [0.0, 5024.16, 8532.40])
    want("2025 two awards", couple(year=2025)[0], 0.0)
    want("only hours", couple(carers_allowance_reported=0)[0], 1.0)
    want("award but no hours", couple(care_hours=0)[0], 0.0)
    want("negative earnings", couple(self_employment_income=-3000)[0], 0.0)
    want("both barred", couple(elder={"age": 19, "is_barred_from_carer_support_payment_by_education": True})[4:], [0.0, 0.0])
    assert not out, out
