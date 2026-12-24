"""Throwaway: a lost payment in the marginal rate that apply_dynamics uses."""

import pytest

from policyengine_uk import Microsimulation
from policyengine_uk.model_api import Scenario

Y = 2025


def run(people, change):
    names = [f"p{i}" for i in range(len(people))]
    s = {
        "people": {n: {k: {Y: v} for k, v in p.items()} for n, p in zip(names, people)},
        "benunits": {"b": {"members": names, "would_claim_uc": {Y: False}, "claims_all_entitled_benefits": {Y: False}}},
        "households": {"h": {"members": names, "country": {Y: "ENGLAND"}, "council_tax": {Y: 0},
                             "household_energy_payment": {Y: 0}, "household_weight": {Y: 1}}},
    }
    sim = Microsimulation(situation=s, scenario=Scenario(parameter_changes=change))
    r = sim.apply_dynamics(Y).progression.iloc[0]
    return [round(float(r[c]), 4) for c in ("deriv_baseline", "deriv_scenario", "wage_rel_change", "substitution_response", "income_response", "total_response")]


NI = {"gov.hmrc.national_insurance.class_1.rates.employee.main": {"2025": 0.06}}
TAX = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2025": 0.19}}
MAN = dict(gender="MALE", employment_status="FT_EMPLOYED", hours_worked=1_900)
STUDENT = dict(age=30, in_HE=True, is_parent=True, gender="FEMALE", employment_status="STUDENT")


def test_show():
    out = ["", "columns: keeps before, keeps after, relative change, substitution, income, total"]
    for pay in (14_800, 14_900, 15_800, 15_900, 17_900, 18_500, 18_900, 19_000):
        out.append(f"partner {pay} NI cut {run([dict(MAN, age=45, employment_income=pay), STUDENT, dict(age=8)], NI)}")
    carer = dict(MAN, age=40, employment_income=10_000, private_pension_income=6_000, care_hours=40, carers_allowance_reported=4_331.60)
    out.append(f"carer 10000 basic rate 19% {run([carer], TAX)}")
    pytest.fail("\n".join(out))
