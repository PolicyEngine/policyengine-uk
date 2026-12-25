"""Throwaway: an entered ESA award and the default support component, #3632. Always fails with a table."""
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
W = {"weekly_hours": 20, "employment_income": 10400}


def couple(a, b, year=2025, region="NORTH_EAST", ages=(45, 42), **unit):
    return (year, region, {**HB, **unit}, {
        "a": {"age": ages[0], "is_claimant_or_partner": True, **a}, "b": {"age": ages[1], "is_claimant_or_partner": True, **b}})


CASES = {
    "entered 5200, a works 20h, support not stated": couple(W, {}, esa_income=5200),
    "entered 5200, nobody works, support not stated": couple({}, {}, esa_income=5200),
    "entered 5200, b works 20h, support not stated": couple({}, W, esa_income=5200),
    "entered 5200, a works 20h, 2019": couple({**W, "employment_income": 9000}, {}, 2019, esa_income=5200),
    "entered 5200, a works 20h, London": couple(W, {}, region="LONDON", esa_income=5200, housing_benefit_pre_benefit_cap=24000),
    "entered 5200, a works 20h, NI": couple(W, {}, region="NORTHERN_IRELAND", esa_income=5200),
    "entered 5200, a works 20h, Scotland": couple(W, {}, region="SCOTLAND", esa_income=5200),
    "entered 5200, a works 20h, b over pension age": couple(W, {}, ages=(50, 68), esa_income=5200),
    "both report, a works 20h, support not stated": couple({**W, "esa_income_reported": 4000}, {"esa_income_reported": 1200}),
    "entered 5200, a works 20h, b contributory": couple(W, {"esa_contrib_reported": 2600}, esa_income=5200),
}


def test_chosen():
    run(CASES, ["is_on_income_related_esa", "has_own_esa_award", "esa_includes_support_component", "esa_income",
                "is_housing_benefit_benefit_cap_exempt_specified_benefit", "housing_benefit", "household_net_income"], "chosen 3632 b")
