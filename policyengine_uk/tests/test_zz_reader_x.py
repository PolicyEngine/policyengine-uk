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
    for a, b in [(16, 17), (17, 17), (17, 18), (18, 18), (18, 19)]:
        for same in (True, False):
            L.append(f"{a} {b} both given as partners, same person {same} | " + run(2026, [dict(age=x, care_hours=20, is_claimant_or_partner=True) for x in (a, b)], {"is_married": True, "partners_care_for_same_severely_disabled_person": same}))
    for y in (2017, 2019, 2020, 2022, 2029, 2031):
        L.append(f"{y} ages 17 18 19 20 | " + " / ".join(run(y, [dict(age=a, care_hours=16)])[:14] for a in (17, 18, 19, 20)))
    pytest.fail("\n".join(L), pytrace=False)
