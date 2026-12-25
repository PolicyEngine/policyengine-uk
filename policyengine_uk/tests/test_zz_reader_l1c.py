"""Throwaway: chosen homes for #3632. Always fails with a table."""
import numpy as np
import pytest

from policyengine_uk import Simulation


def run(cases, variables, title):
    """Each home in the order given and reversed."""
    rows = []
    for name, (year, region, unit, people) in cases.items():
        got = []
        for order in (list(people), list(people)[::-1]):
            sim = Simulation(situation={
                "people": {m: {k: {year: v} for k, v in people[m].items()} for m in order},
                "benunits": {"f": {"members": order, **{k: {year: v} for k, v in unit.items()}}},
                "households": {"h": {"members": order, "region": {year: region}}},
            })
            res = {}
            for v in variables:
                x = np.round(np.asarray(sim.calculate(v, year)).astype(float), 2)
                if sim.tax_benefit_system.variables[v].entity.key == "person":
                    res[v] = {m: q for m, q in sorted(zip(order, x.tolist())) if q}
                else:
                    res[v] = x.tolist()
            got.append(res)
        same = got[0] == got[1]
        rows.append(f"CASE {name} | orders agree {same} | {got[0]}" + ("" if same else f" || REV {got[1]}"))
    pytest.fail(title + "\n" + "\n".join(rows), pytrace=False)


HB = {"would_claim_uc": False, "housing_benefit_pre_benefit_cap": 20000, "would_claim_housing_benefit": True}
WORK20 = {"weekly_hours": 20, "employment_income": 10400}
SUP, NOSUP = {"esa_includes_support_component": True}, {"esa_includes_support_component": False}


def couple(a, b, year=2025, region="NORTH_EAST", unit=HB, ages=(45, 42), **more):
    return (year, region, {**unit, **more}, {
        "a": {"age": ages[0], "is_claimant_or_partner": True, **a}, "b": {"age": ages[1], "is_claimant_or_partner": True, **b}})


CASES = {
    "only a reports ESA, works 20h, support": couple({**WORK20, **SUP, "esa_income_reported": 4000}, NOSUP),
    "only a reports ESA, no work, support": couple({**SUP, "esa_income_reported": 4000}, NOSUP),
    "only a reports ESA, works 20h, support; b eligible with support": couple({**WORK20, **NOSUP, "esa_income_reported": 4000}, SUP),
    "both report, a works 20h with support": couple({**WORK20, **SUP, "esa_income_reported": 4000}, {**NOSUP, "esa_income_reported": 1200}),
    "both report, a works 20h with support, 2019": couple({**WORK20, "employment_income": 8400, **SUP, "esa_income_reported": 4000}, {**NOSUP, "esa_income_reported": 1200}, 2019),
    "both report, a works 20h with support, NI": couple({**WORK20, **SUP, "esa_income_reported": 4000}, {**NOSUP, "esa_income_reported": 1200}, region="NORTHERN_IRELAND"),
    "both report, a works 25h": couple({"weekly_hours": 25, "employment_income": 13000, **SUP, "esa_income_reported": 4000}, {**NOSUP, "esa_income_reported": 1200}),
    "both report, a works 25h and is a carer": couple({"weekly_hours": 25, "employment_income": 13000, "is_carer_for_benefits": True, **SUP, "esa_income_reported": 4000}, {**NOSUP, "is_carer_for_benefits": False, "esa_income_reported": 1200}),
    "both report, neither works, a support": couple({**SUP, "esa_income_reported": 4000}, {**NOSUP, "esa_income_reported": 1200}),
    "both report, a over pension age, b works 20h": couple({**SUP, "esa_income_reported": 4000}, {**NOSUP, **WORK20, "esa_income_reported": 1200}, ages=(70, 50)),
    "JSA both report, a works 20h": couple({**WORK20, "jsa_income_reported": 3000}, {"jsa_income_reported": 1000}),
    "JSA only a reports, works 20h": couple({**WORK20, "jsa_income_reported": 3000}, {}),
    "JSA entered, a works 20h": couple(WORK20, {}, jsa_income=3000),
    "ESA entered, same age, a support": couple(SUP, NOSUP, ages=(45, 45), esa_income=3000),
    "ESA entered, same age, b household head": couple({**SUP, "is_household_head": False}, {**NOSUP, "is_household_head": True}, ages=(45, 45), esa_income=3000),
    "ESA entered, a has contributory but works 20h": couple({**WORK20, "esa_contrib": 2600, **SUP}, NOSUP, esa_income=3000),
    "ESA entered, both contributory": couple({"esa_contrib": 2600, **SUP}, {"esa_contrib": 2600, **NOSUP}, esa_income=3000),
    "ESA entered, young b contributory with support": couple(NOSUP, {"esa_contrib": 2600, **SUP}, esa_income=3000),
}


def test_chosen():
    run(CASES, ["is_on_income_related_esa", "is_on_income_based_jsa", "has_own_esa_award", "esa_income", "jsa_income",
                "is_housing_benefit_benefit_cap_exempt_specified_benefit", "housing_benefit", "council_tax_reduction",
                "household_net_income"], "chosen 3632")
