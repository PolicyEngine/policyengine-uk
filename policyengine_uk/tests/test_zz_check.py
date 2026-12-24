import numpy as np
import pytest
from policyengine_core.parameters import Parameter, ParameterNode

from policyengine_uk import Simulation
from policyengine_uk import tax_benefit_system as t
from policyengine_uk.model_api import Scenario
from policyengine_uk.parameters.gov.economic_assumptions import (
    create_economic_assumption_indices as m,
)

CPI = [0.022, 0.035, 0.043, 0.027, 0.023, 0.011, 0.001, 0.011, 0.028, 0.023, 0.017, 0.006, 0.04]
RPI = [0.018, 0.008, 0.016, 0.007, 0.047, 0.006, 0.020, 0.024, 0.032, 0.026, 0.022, 0.003, 0.059]
G = "gov.economic_assumptions.yoy_growth.obr."
KEEP = dict(m.INDEX_BASES)


def raw(old, edits):
    tree = t.statutory_parameters()
    obr = tree.gov.economic_assumptions.yoy_growth.obr
    if old:
        for s, v in (("consumer_price_index", CPI), ("rpi", RPI)):
            for i, x in enumerate(v):
                (e,) = [e for e in getattr(obr, s).values_list if e.instant_str == f"{2009 + i}-01-01"]
                e.value = x
    for s, d in edits.items():
        for y, x in d.items():
            (e,) = [e for e in getattr(obr, s).values_list if e.instant_str == f"{y}-01-01"]
            e.value = x
    return tree


def leaves(old, edits):
    if old:
        m.INDEX_BASES.clear()
    try:
        out, _ = t.process_parameter_tree(raw(old, edits))
    finally:
        m.INDEX_BASES.update(KEEP)
    return {
        p.name: p
        for k, c in out.children.items()
        if k != "baseline" and isinstance(c, ParameterNode)
        for p in c.get_descendants()
        if isinstance(p, Parameter)
    }


@pytest.mark.parametrize(
    "edits",
    [
        {},
        {"consumer_price_index": {2024: 0.06, 2027: 0.0}, "rpi": {2023: 0.01, 2028: -0.02}},
        {"consumer_price_index": {2018: 0.05, 2021: 0.10}, "rpi": {2021: 0.02, 2020: -0.03}},
    ],
    ids=["law", "later", "past"],
)
def test_params(edits):
    a, b = leaves(True, edits), leaves(False, edits)
    assert set(a) == set(b)
    rows, late = [], []
    for n in a:
        days = sorted({e.instant_str for p in (a[n], b[n]) for e in p.values_list if "2009" <= e.instant_str < "2101"} | {f"{y}-07-01" for y in range(2009, 2076)})
        d = [(x, a[n](x), b[n](x)) for x in days if a[n](x) != b[n](x)]
        if d:
            rows.append(f"{n} {len(d)} first {d[0]} last {d[-1]}")
            if "economic_assumptions" not in n:
                late.append(n)
    pytest.fail(f"{len(a)} params; outside EA {len(late)}: {late[:60]}\n" + "\n".join(r for r in rows if "economic_assumptions" in r))


def sim(old, situation, changes=None):
    c = dict(changes or {})
    if old:
        m.INDEX_BASES.clear()
        for s, v in (("consumer_price_index", CPI), ("rpi", RPI)):
            c.setdefault(G + s, {**{f"{2009 + i}-01-01.{2009 + i}-12-31": x for i, x in enumerate(v)}, **{}})
    try:
        s = Simulation(situation=situation, scenario=Scenario(parameter_changes=c) if c else None)
        s.tax_benefit_system.parameters
        return s
    finally:
        m.INDEX_BASES.update(KEEP)


def people(year, persons, household=None, region="LONDON"):
    names = list(persons)
    return {
        "people": {n: {"age": {year: 70}, **p} for n, p in persons.items()},
        "benunits": {f"b{n}": {"members": [n]} for n in names},
        "households": {"h": {"members": names, "region": {year: region}, **(household or {})}},
    }


def both(situation, calls, changes=None):
    out = []
    for old in (True, False):
        s = sim(old, situation, changes)
        out.append([np.round(np.asarray(s.calculate(v, y), dtype=float), 4).tolist() for v, y in calls])
    return "\n".join(f"  {c} main {x} fix {y}" for c, x, y in zip(calls, *out))


def test_pensions():
    S = {
        "e18": {"private_pension_income": {2018: 10_000}},
        "e20": {"private_pension_income": {2020: 10_000}},
        "e21": {"private_pension_income": {2021: 10_000}},
        "e22": {"private_pension_income": {2022: 10_000}},
        "zero": {"private_pension_income": {2021: 0}},
        "neg": {"private_pension_income": {2021: -500}},
    }
    r = [n + "\n" + both(people(2021, {n: p}), [("private_pension_income", y) for y in (2019, 2021, 2022, 2025, 2029)]) for n, p in S.items()]
    r.append("together\n" + both(people(2021, S | {"none": {}}), [("private_pension_income", y) for y in (2022, 2029)]))
    pytest.fail("\n".join(r))


def test_incomes():
    r = []
    for y, x in ((2015, 20_000), (2017, -1_000), (2018, 0), (2020, 20_000), (2021, 20_000), (2025, 25_700)):
        r.append(both(people(y, {"a": {}}, {"household_net_income": {y: x}}), [("real_household_net_income", y), ("inflation_adjustment", y), ("inflation_adjustment_ahc", y)]))
    s = people(2025, {"a": {}}, {"equiv_hbai_household_net_income": {2025: 23_204.36}})
    r.append(both(s, [("poverty_threshold_bhc", 2025), ("in_poverty_bhc", 2025), ("poverty_threshold_bhc", 2020), ("poverty_threshold_fye2011_bhc", 2029), ("poverty_threshold_ahc", 2029)]))
    r.append("base 2015\n" + both(people(2026, {"a": {}}), [("inflation_adjustment", y) for y in (2015, 2021, 2026)], {"gov.simulation.price_base_year": 2015}))
    r.append("cpi input 2016\n" + both(people(2016, {"a": {"childcare_expenses": {2016: 1000}}}), [("childcare_expenses", y) for y in (2018, 2020, 2021, 2026)]))
    r.append("cpi input 2021\n" + both(people(2021, {"a": {"childcare_expenses": {2021: 1000}}}), [("childcare_expenses", y) for y in (2022, 2026)]))
    pytest.fail("\n".join(r))


def test_hb_band():
    r = []
    for x in (0, 20_664.59, 20_664.61, 20_664.62, 20_664.64):
        p = {"housing_benefit_individual_non_dep_deduction_eligible": {2029: True}, "age": {2029: 30}, "housing_benefit_non_dep_gross_income": {2029: x}, "weekly_hours": {2029: 20}, "universal_credit_pre_benefit_cap": {2029: 0}}
        s = people(2029, {"a": p})
        s["benunits"]["ba"].update({k: {2029: 0} for k in ("child_tax_credit", "working_tax_credit", "child_benefit")})
        s["people"]["a"].pop("universal_credit_pre_benefit_cap")
        s["benunits"]["ba"]["universal_credit_pre_benefit_cap"] = {2029: 0}
        r.append(f"{x}\n" + both(s, [("household_benefits_individual_non_dep_deduction", 2029)]))
    pytest.fail("\n".join(r))


def test_loans():
    r = [both(people(y, {"a": {}}), [(v, y) for v in ("plan_1_interest_rate", "plan_2_interest_rate", "plan_4_interest_rate", "plan_5_interest_rate", "postgraduate_interest_rate")]) for y in range(2015, 2023)]
    pytest.fail("\n".join(r))


@pytest.mark.parametrize("region", ["SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST"])
def test_nations(region):
    s = people(2027, {"w": {"age": {2027: 35}, "employment_income": {2027: 60_000}}, "k": {"age": {2027: 3}}, "p": {"private_pension_income": {2027: 9_000}}}, {"bus_fare_spending_reported": {2027: 300}} if False else None, region)
    pytest.fail(both(s, [(v, y) for y in (2024, 2027, 2029, 2035) for v in ("income_tax", "national_insurance", "household_net_income", "inflation_adjustment")]))


@pytest.mark.parametrize("old", [True, False])
@pytest.mark.parametrize("change", [{"2021": 0.10}, {"2015": 0.0}, {"2019-01-01.2019-12-31": -1.0}, -1.0, 1.0])
def test_reform(old, change):
    s = people(2018, {"a": {"childcare_expenses": {2018: 1000}}})
    if old:
        m.INDEX_BASES.clear()
    try:
        x = Simulation(situation=s, scenario=Scenario(parameter_changes={G + "consumer_price_index": change}))
        out = [float(x.calculate(v, y)[0]) for v in ("childcare_expenses", "inflation_adjustment") for y in (2018, 2020, 2021, 2026)]
    except Exception as e:
        out = repr(e)[:200]
    finally:
        m.INDEX_BASES.update(KEEP)
    pytest.fail(f"bases={'off' if old else 'on'} {change}: {out}")


def test_no_assumptions():
    from policyengine_uk.scenarios import no_economic_assumptions

    x = Simulation(situation=people(2023, {"a": {"private_pension_income": {2021: 10_000}}}), scenario=no_economic_assumptions)
    pytest.fail(str([[float(x.calculate(v, y)[0]) for y in (2021, 2022, 2025, 2030)] for v in ("private_pension_income", "inflation_adjustment")]))
