"""Throwaway: chosen homes for #3382, each in two orders. Always fails with a table."""
import numpy as np
import pytest

from policyengine_uk import Simulation

V = ["carers_allowance", "carer_support_payment", "is_entitled_to_carer_benefit", "uc_carer_element_included_for_claimant",
     "state_pension", "universal_credit", "pension_credit", "income_tax", "household_net_income"]
CARER = {"care_hours": 35, "would_claim_carers_allowance": True}
KID = {"age": 8, "dla_sc_category": "HIGHER", "is_claimant_or_partner": False}


def home(region, **people):
    return region, people


def pensioner_couple(elder_head, elder_age=70, sp=9000, elder=None, younger=None, region="NORTH_WEST", state=True):
    e = {"age": elder_age, "is_claimant_or_partner": True, "state_pension_reported": sp, **CARER, **(elder or {})}
    y = {"age": 60, "is_claimant_or_partner": True, "state_pension_reported": 0, **CARER, **(younger or {})}
    if state:
        e["is_benunit_head"], y["is_benunit_head"] = elder_head, not elder_head
    return home(region, elder=e, younger=y)


CASES = {
    "elder SP, younger is head": (2026, pensioner_couple(False)),
    "elder SP, elder is head": (2026, pensioner_couple(True)),
    "elder SP, no head stated": (2026, pensioner_couple(False, state=False)),
    "elder SP, younger head, 2024": (2024, pensioner_couple(False)),
    "elder SP, younger head, Scotland": (2026, pensioner_couple(False, region="SCOTLAND")),
    "elder SP, younger head, NI": (2026, pensioner_couple(False, region="NORTHERN_IRELAND")),
    "elder SP 12k+10k pension, younger head": (2026, pensioner_couple(False, elder={"private_pension_income": 20000})),
    "elder on contributory ESA 58 v head 50": (2026, pensioner_couple(False, 58, 0, elder={"esa_contrib_reported": 7000}, younger={"age": 50})),
    "elder pays tax, head pays none": (2026, pensioner_couple(False, 58, 0, elder={"private_pension_income": 30000}, younger={"age": 50})),
    "both SP, younger head": (2026, pensioner_couple(False, younger={"age": 68, "state_pension_reported": 2000})),
    "default same person: allowance+LCWRA": (2026, home("NORTH_WEST",
        elder={"age": 40, "is_claimant_or_partner": True, **CARER, "uc_limited_capability_for_WRA": True, "is_benunit_head": True},
        younger={"age": 38, "is_claimant_or_partner": True, "care_hours": 35, "uc_limited_capability_for_WRA": False, "is_benunit_head": False},
        kid=KID)),
}


def test_chosen():
    rows = []
    for name, (year, (region, people)) in CASES.items():
        got = []
        for order in (list(people), list(people)[::-1]):
            sim = Simulation(situation={
                "people": {m: {k: {year: v} for k, v in people[m].items()} for m in order},
                "benunits": {"f": {"members": order}},
                "households": {"h": {"members": order, "region": {year: region}}},
            })
            res = {}
            for v in V:
                x = np.round(np.asarray(sim.calculate(v, year)).astype(float), 2)
                res[v] = {m: q for m, q in zip(order, x.tolist()) if q} if len(x) == len(order) else x.tolist()
            got.append(res)
        rows.append(f"CASE {name} | orders agree {got[0] == got[1]} | {got[0]}" + ("" if got[0] == got[1] else f" || REV {got[1]}"))
    pytest.fail("chosen\n" + "\n".join(rows), pytrace=False)
