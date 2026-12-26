import base64, json, zlib
from functools import cache
from unittest.mock import patch
import numpy as np, pytest
from policyengine_uk import CountryTaxBenefitSystem, Simulation


@cache
def system():
    return CountryTaxBenefitSystem()


def sim_of(sit):
    with patch("policyengine_uk.simulation.CountryTaxBenefitSystem", side_effect=system().clone):
        return Simulation(situation=sit)


BU = ["council_tax_benefit", "council_tax_reduction_tax_deduction", "council_tax_reduction_working_age_earnings_disregard", "council_tax_reduction_applicable_income", "universal_credit", "housing_benefit"]
PE = ["council_tax_reduction_working_age_person_earned_income", "income_tax"]
def one(year, la, **p):
    p = {"age": 40, "weekly_hours": 12, **p}
    return {"people": {"a": {k: {year: v} for k, v in p.items()}},
            "benunits": {"f": {"members": ["a"], "would_claim_uc": {year: False}, "would_claim_council_tax_reduction": {year: True}}},
            "households": {"h": {"members": ["a"], "region": {year: "LONDON"}, "local_authority": {year: la}, "council_tax": {year: 2080.0}}}}


CR = dict(receives_limited_capability_for_work_credits=True)
ESA = dict(esa_contrib_reported=7586.80, esa_includes_support_component=True)


def test_cases():
    C = []
    for la in ("MERTON", "KINGSTON_UPON_THAMES", "NEWHAM"):
        for w, r in ((10583, 0), (10600, 0), (11500, 0), (11500, 900), (12500, 1000), (13000, 0)):
            C.append((la, dict(employment_income=w, employment_income_tax_paid=r, **ESA)))
        C.append((la, dict(employment_income=10600, employment_income_tax_paid=0, esa_contrib_reported=7586.80, esa_includes_support_component=False)))
        C.append((la, dict(employment_income=12600, employment_income_tax_paid=0, **CR)))
        C.append((la, dict(employment_income=11970, employment_income_tax_paid=1116, **CR)))
        C.append((la, dict(employment_income=round(11970 / 50 * 52, 2), employment_income_tax_paid=round(1116 / 50 * 52, 2), **CR)))
    L = []
    for la, p in C:
        for ct in (2080.0, 2146.76):
            x = one(2026, la, **p); x["households"]["h"]["council_tax"] = {2026: ct}
            s = sim_of(x)
            L.append(f"C {la[:8]} {p} ct{ct}: " + " ".join(f"{float(s.calculate(o, 2026)[0]):.2f}" for o in BU[:4]))
    pytest.fail("\n" + "\n".join(L), pytrace=False)
