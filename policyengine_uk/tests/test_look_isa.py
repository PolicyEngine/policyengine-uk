import json
import numpy as np, pandas as pd, pytest
from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data.dataset_schema import UKMultiYearDataset
from policyengine_uk.tests.test_savings_income_uprating import ADDITIVE, LEGACY, dataset

T = "individual_savings_account_interest_income"
D = "non_cash_isa_cash_interest"
S = "savings_interest_income"
O = "other_investment_income"
C = "isa_cash_interest_flat_rate_charge"
ON = {"gov.hmrc.isa.cash_interest_charge.in_effect": {"2027": True}}


def row(s=0, d=0, o=0, t=0):
    return {S: s, D: d, O: o, T: t}


def get(sim, name, year):
    return [round(float(x), 2) for x in np.asarray(sim.calculate(name, year))]


def show(tag, **out):
    raise AssertionError("LOOK " + tag + " " + json.dumps(out))


def sit(*people, together=False, reform=ON):
    m = {f"p{i}": {"age": {2026: 40}, **p} for i, p in enumerate(people)}
    g = {"g": {"members": list(m)}} if together else {n: {"members": [n]} for n in m}
    return Simulation(situation={"people": m, "benunits": g, "households": g}, reform=reform)


def test_report():
    out = {}
    s = sit({T: {2026: 500, 2027: 500}, D: {2026: 475}})
    out["direct"] = [get(s, v, 2027) for v in (T, D, C)]
    m = Microsimulation(dataset=UKMultiYearDataset(datasets=[dataset(y, LEGACY, [row(2000, 475, 300, 500)]) for y in (2025, 2026)]), reform=ON)
    out["legacy"] = {y: [get(m, v, y)[0] for v in (T, D, C)] for y in (2026, 2027, 2028, 2033)}
    m = Microsimulation(dataset=UKMultiYearDataset(datasets=[dataset(y, ADDITIVE, [row(2000, 100, 300, 500)]) for y in (2023, 2025)]))
    out["gap"] = [get(m, v, 2024)[0] for v in (S, D, O, T)]
    ds = dataset(2032, ADDITIVE, [row(o=51_742.21)]); ds.person["employment_income"] = 0.0
    m = Microsimulation(dataset=ds)
    out["edge"] = [get(m, v, 2033)[0] for v in (O, "savings_allowance", "income_tax")]
    show("report", **out)


def test_people():
    out = {}
    out["mixed"] = get(sit({T: {2026: 500, 2027: 500}, D: {2026: 475}}, {T: {2026: 500}, D: {2026: 475}}, {D: {2026: 475}},
                           {T: {2026: 500, 2027: -10}, D: {2026: 0}}, {T: {2026: 500, 2027: 0}, D: {2026: 0}}, {T: {2027: 503.5}, D: {2026: 475}}, {}, together=True), D, 2027)
    s = sit({T: {2026: 500, 2027: -10}, D: {2026: 475}})
    out["neg"] = [get(s, v, 2027) for v in (T, D, C)]
    # Order, a later input, a deletion, a clone, a subset.
    s = sit({T: {2026: 500}, D: {2026: 475}}, {T: {2026: 500}, D: {2026: 100}})
    a = get(s, D, 2027); s.set_input(T, 2027, [500, 500]); b = get(s, D, 2027); c = get(s.clone(), D, 2028)
    s.delete_arrays(T, 2027); d = get(s, D, 2027)
    out["life"] = [a, b, c, d]
    s = sit({T: {2026: 500, 2027: 500}, D: {2026: 475}}, {T: {2026: 500}, D: {2026: 475}})
    s.trace = True
    out["trace"] = [get(s, D, 2027), get(s, D, "2028")]
    s = sit({T: {2026: 500}, D: {2026: 475, 2027: 600}}, {T: {2026: 500, 2027: 400}, D: {2026: 475}})
    out["both"] = {y: [get(s, v, y) for v in (T, D)] for y in (2027, 2028)}
    show("people", **out)


def test_reforms():
    out = {}
    from policyengine_uk.model_api import Reform, Variable
    base = {T: {2026: 500, 2027: 500}, D: {2026: 475}}
    class n(Reform):
        def apply(self): self.neutralize_variable(T)
    s = sit(base, reform=n); out["neutral_total"] = [get(s, v, 2027) for v in (T, D)]
    class n2(Reform):
        def apply(self): self.neutralize_variable(D)
    s = sit(base, reform=n2); out["neutral_detail"] = [get(s, v, 2027) for v in (T, D)]
    s = sit(base, reform={"gov.economic_assumptions.indices.obr.per_capita.savings_income": {"2027": 4.0}})
    out["index_cut"] = [get(s, v, 2027) for v in (T, D)]
    m = Microsimulation(dataset=dataset(2026, LEGACY, [row(2000, 475, 300, 500), row(2000, 0, 300, 0), row(2000, 600, 0, 500)]), reform=ON)
    out["legacy_single"] = {y: [get(m, T, y), get(m, D, y), get(m, C, y), np.asarray(m.baseline.calculate(D, y)).round(2).tolist()] for y in (2026, 2027, 2032, 2034)}
    show("reforms", **out)


def test_worked():
    out = {}
    s = sit({"employment_income": {2025: 30000, 2026: 30000}, S: {2025: 3000}}, reform=None)
    out["worked"] = {v: get(s, v, 2026) for v in (S, "savings_allowance", "income_tax", "savings_income_tax", "earned_income_tax")}
    p = s.tax_benefit_system.parameters
    ix = "gov.economic_assumptions.indices."
    names = {"new": "obr.per_capita.savings_income", "gdp": "obr.per_capita.gdp", "hh": "ons.household_interest_income"}
    lv = {}
    for k, nme in names.items():
        try:
            q = p.get_child(ix + nme); lv[k] = {y: q(f"{y}-01-01") for y in range(2031, 2075)}
        except Exception as e:
            out[k] = str(e)[:80]
    for k in ("gdp", "hh"):
        if k in lv:
            for src in (2031, 2032):
                r = [(abs(lv["new"][y] / lv["new"][src] / (lv[k][y] / lv[k][src]) - 1) * 50000, y) for y in range(src + 1, 2075)]
                out[f"{k}{src}"] = [round(max(r)[0], 3), max(r)[1], round(max(x for x in r if x[1] <= 2040)[0], 3)]
    show("worked", **out)


def test_export():
    """Take the situation's inputs out and back."""
    s = sit({T: {2026: 500, 2027: 500}, D: {2026: 475}}, {T: {2026: 500}, D: {2026: 475}})
    out = {"before": get(s, D, 2027)}
    try:
        df = s.to_input_dataframe()
        out["cols"] = [c for c in df.columns if "isa" in c.lower() or "savings_account" in c]
        out["back"] = get(Microsimulation(dataset=df), D, 2027)
    except Exception as e:
        out["err"] = repr(e)[:200]
    show("export", **out)
