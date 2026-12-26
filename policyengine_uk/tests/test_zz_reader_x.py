"""Throwaway look at couples, students and edges. Not for merging."""

import pytest

from policyengine_uk import Simulation


def run(year, members, ben=None, region="SCOTLAND"):
    P = {f"p{i}": {k: {year: v} for k, v in m.items()} for i, m in enumerate(members)}
    s = Simulation(situation=dict(people=P, benunits={"b": {"members": list(P), **{k: {year: v} for k, v in (ben or {}).items()}}}, households={"h": {"members": list(P), "region": {year: region}}}))
    c = lambda v: [round(float(x), 2) for x in s.calculate(v, year)]
    return f"grant {c('young_carer_grant')} partner {c('is_claimant_or_partner')} CA {c('carers_allowance')} CSP {c('carer_support_payment')} tax {c('income_tax')} net {c('household_net_income')} hbai {c('hbai_household_net_income')}"


def test_table():
    L = []
    P = lambda a, h=20, **k: dict(age=a, care_hours=h, **k)
    for a, b in [(16, 17), (17, 17), (17, 18), (18, 18), (18, 19)]:
        for ben in (None, {"partners_care_for_same_severely_disabled_person": True}, {"is_married": True, "partners_care_for_same_severely_disabled_person": True}):
            L.append(f"couple {a} {b} {ben} | " + run(2026, [P(a), P(b)], ben))
    L.append("siblings 16 17 with parent | " + run(2026, [dict(age=45, employment_income=20000), P(16), P(17)]))
    L.append("siblings, second flagged as not qualifying | " + run(2026, [dict(age=45, employment_income=20000), P(16), P(17, cares_for_severely_disabled_person=False)]))
    for y in (2023, 2024, 2025, 2026):
        for cl in (True, False):
            for edu in ("UPPER_SECONDARY", "NOT_IN_EDUCATION"):
                L.append(f"{y} 17 at school={edu} 35h claims={cl} | " + run(y, [dict(age=45, employment_income=20000), P(17, 35, would_claim_carers_allowance=cl, current_education=edu)]))
    for a in (15.99, 16, 18.99, 19, 19.88, 20):
        L.append(f"2025 age {a} | " + run(2025, [P(a)]))
    L.append("tax: 18, pay 12570 + grant 2026 | " + run(2026, [P(18, 20, employment_income=12570)]))
    pytest.fail("\n".join(L), pytrace=False)
