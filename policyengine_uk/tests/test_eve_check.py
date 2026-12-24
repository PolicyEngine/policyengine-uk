"""Throwaway look at households for the check of #3225."""

import random

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

A = "council_tax_reduction_local_working_age_child_amounts"
LEFT = {"age": 18, "current_education": "NOT_IN_EDUCATION", "is_before_child_benefit_terminal_date": True}
LIMITED = {2017: 66.90, 2018: 66.90, 2019: 66.90, 2020: 68.27, 2021: 68.60, 2022: 70.80, 2023: 77.78, 2024: 83.24, 2025: 84.66}


def build(homes, year):
    data = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(homes):
        names = []
        for j, p in enumerate(h["people"]):
            n = f"p{i}_{j}"
            names.append(n)
            data["people"][n] = {k: {year: v} for k, v in p.items()}
        data["benunits"][f"b{i}"] = {
            "members": names,
            "would_claim_uc": {year: h.get("uc", False)},
            "would_claim_council_tax_reduction": {year: True},
        }
        data["households"][f"h{i}"] = {
            "members": names,
            "region": {year: h.get("region", "LONDON")},
            "local_authority": {year: h["la"]},
            "tenure_type": {year: "OWNED_OUTRIGHT"},
            "council_tax": {year: h.get("ct", 2_000)},
            "savings": {year: 0},
        }
    return data


def run(homes, year, reform=None, zero=False):
    kw = {"scenario": Scenario(parameter_changes=reform)} if reform else {}
    s = Simulation(situation=build(homes, year), **kw)
    if zero:
        s.set_input(A, year, np.zeros(len(homes)))
    return s


def kids(*k):
    return [{"age": 40, "private_pension_income": 17_000}, *k]


NAMED = [
    {"la": "NEWHAM", "people": kids(LEFT, {"age": 7}, {"age": 4})},
    {"la": "NEWHAM", "people": kids({"age": 12, "is_placed_for_adoption": True}, {"age": 7}, {"age": 1}, {"age": 0})},
    {"la": "NEWHAM", "people": kids({"age": 7}, {"age": 4}, {"age": 3})},
    {"la": "NEWHAM", "people": kids({"age": 7}, {"age": 4}, {"age": 3}, {"age": 1})},
    {"la": "NEWHAM", "people": kids({"age": 4})},
    {"la": "NEWHAM", "people": kids()},
    {"la": "KINGSTON_UPON_THAMES", "people": kids(LEFT, {"age": 7}, {"age": 4})},
    {"la": "MERTON", "people": kids(LEFT, {"age": 7}, {"age": 4})},
    {"la": "WESTMINSTER", "people": kids(LEFT, {"age": 7}, {"age": 4})},
    {"la": "MAIDSTONE", "region": "SOUTH_EAST", "people": kids(LEFT, {"age": 7}, {"age": 4})},
    {"la": "CARDIFF", "region": "WALES", "people": kids(LEFT, {"age": 7}, {"age": 4})},
    {"la": "GLASGOW_CITY", "region": "SCOTLAND", "people": kids(LEFT, {"age": 7}, {"age": 4})},
    {"la": "BELFAST", "region": "NORTHERN_IRELAND", "people": kids(LEFT, {"age": 7}, {"age": 4})},
]


def counts(year, reform=None):
    return np.round(run(NAMED, year, reform).calculate(A, year) / 52 / LIMITED[year], 3).tolist()


def test_named_2025():
    s = run(NAMED, 2025)
    assert counts(2025) == [3, 1, 2, 2, 1, 0, 2, 3, 3, 0, 0, 0, 0]
    assert s.calculate("council_tax_reduction", 2025)[0] == pytest.approx(1_600, abs=0.01)
    assert s.calculate("council_tax_reduction_applicable_amount", 2025)[0] == pytest.approx(17_993.56, abs=0.01)


@pytest.mark.parametrize("year", [2019, 2022, 2024])
def test_named_other_years(year):
    assert counts(year)[:9] == [3, 1, 2, 2, 1, 0, 2, 3, 3]


SPAN = "2017-01-01.2030-12-31"
NEW = "gov.local_authorities.newham.council_tax_reduction.working_age.applicable_amount.child_limit"
CTC = "gov.dwp.tax_credits.child_tax_credit.limit.child_count"


@pytest.mark.parametrize(
    "reform, want",
    [
        ({NEW: {SPAN: np.inf}}, [3, 3, 3, 4, 1, 0, 2, 3, 3]),
        ({NEW: {SPAN: 3}}, [3, 3, 3, 2, 1, 0, 2, 3, 3]),
        ({CTC: {SPAN: np.inf}}, [3, 3, 3, 4, 1, 0, 2, 3, 3]),
        ({CTC: {SPAN: 3}}, [3, 2, 3, 3, 1, 0, 2, 3, 3]),
    ],
)
def test_reforms(reform, want):
    assert counts(2025, reform)[:9] == want


@pytest.mark.parametrize("year", [2016, 2018, 2021, 2025, 2026])
def test_nobody_loses(year):
    rng = random.Random(year)
    homes = []
    for _ in range(300):
        la = rng.choice(["NEWHAM", "KINGSTON_UPON_THAMES", "MERTON", "WESTMINSTER"])
        adult = {"age": rng.choice([19, 24, 40, 60, 72])}
        adult[rng.choice(["employment_income", "private_pension_income", "self_employment_income"])] = rng.choice(
            [0, 1, 5_000, 12_000, 17_000, 25_000, 60_000]
        )
        if rng.random() < 0.1:
            adult = {"age": 40, "self_employment_income": -3_000}
        ch = [
            dict({"age": rng.randint(0, 15)}, **({"dla_sc_category": "HIGHER"} if rng.random() < 0.2 else {}))
            for _ in range(rng.randint(0, 5))
        ]
        homes.append({"la": la, "people": [adult, *ch], "uc": rng.random() < 0.3, "ct": rng.choice([0, 0.01, 900, 2_000, 4_000])})
    a, b = run(homes, year), run(homes, year, zero=True)
    new, old = (np.asarray(s.calculate("council_tax_reduction", year)) for s in (a, b))
    amounts = np.asarray(a.calculate(A, year))
    assert (new >= old - 0.005).all()
    assert (new <= np.array([h["ct"] for h in homes]) + 0.005).all()
    assert (amounts >= 0).all()
    uc = np.asarray(a.calculate("universal_credit", year)) > 0
    assert np.allclose(new[uc], old[uc], atol=0.005)
    pensioner = np.array([h["people"][0]["age"] == 72 for h in homes])
    childless = np.array([len(h["people"]) == 1 for h in homes])
    assert (amounts[pensioner | childless] == 0).all()
    assert (new > old + 0.01).sum() > 5
