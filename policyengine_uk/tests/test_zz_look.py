import json
import numpy as np
from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data.dataset_schema import UKMultiYearDataset
from policyengine_uk.tests.test_savings_income_uprating import ADDITIVE, LEGACY, dataset

T = "individual_savings_account_interest_income"
D = "non_cash_isa_cash_interest"
S = "savings_interest_income"
O = "other_investment_income"


def row(s=0, d=0, o=0, t=0):
    return {S: s, D: d, O: o, T: t}


def get(sim, name, year):
    return [round(float(x), 2) for x in np.asarray(sim.calculate(name, year))]


def show(tag, **out):
    raise AssertionError("LOOK " + tag + " " + json.dumps(out))


def test_edge():
    ds = dataset(2032, ADDITIVE, [row(o=51_742.21)])
    ds.person["employment_income"] = 0.0
    sim = Microsimulation(dataset=ds)
    show("edge", **{v: get(sim, v, 2033) for v in (O, "savings_allowance", "income_tax")})


def test_gap():
    out = {}
    for tag, c in (("add", ADDITIVE), ("leg", LEGACY)):
        sim = Microsimulation(dataset=UKMultiYearDataset(datasets=[dataset(y, c, [row(2_000, 100, 300, 500)]) for y in (2023, 2025)]))
        for v in (S, D, O, T):
            out[tag + v[:5]] = [get(sim, v, y)[0] for y in (2023, 2024, 2025, 2026)]
    show("gap", **out)


def test_single_year_projection():
    out = {}
    for tag, c in (("add", ADDITIVE), ("leg", LEGACY)):
        sim = Microsimulation(dataset=dataset(2026, c, [row(2_000, 475, 300, 500), row(2_000, 100, 300, 500)]))
        for v in (S, D, O, T):
            out[tag + v[:5]] = [get(sim, v, y) for y in (2026, 2027, 2028, 2032, 2033, 2040)]
    show("single", **out)


def test_rounding_after_2032():
    sim = Microsimulation(dataset=dataset(2030, ADDITIVE, [row(1e6, 1e5, 1e6, 1e6)]))
    show("round", **{v[:5]: [get(sim, v, y)[0] for y in range(2032, 2042)] for v in (S, D, O, T)})


def test_uc():
    out = {}
    for amount in (3_000, 85_000):
        sim = Simulation(
            situation={
                "people": {"a": {"age": {2025: 35, 2026: 35}, "employment_income": {2025: 14_000, 2026: 14_000}, S: {2025: amount}}},
                "benunits": {"b": {"members": ["a"], "would_claim_uc": {2026: True}}},
                "households": {"h": {"members": ["a"], "rent": {2026: 12_000}, "tenure_type": {2026: "RENT_PRIVATELY"}, "region": {2026: "LONDON"}, "savings": {2026: 0}}},
            }
        )
        out[amount] = {v: get(sim, v, 2026) for v in (S, "universal_credit", "income_tax", "uc_unearned_income", "personal_allowance")}
    show("uc", **{str(k): v for k, v in out.items()})


def test_entered():
    out = {}
    for start in (2025, 2026, 2031, 2032):
        for v in (S, O):
            sim = Simulation(situation={"people": {"a": {"age": {start: 45}, v: {start: 1_000_000}}}})
            out[f"{start}{v[:5]}"] = [get(sim, v, y)[0] for y in range(start, 2041)]
    show("entered", **out)
