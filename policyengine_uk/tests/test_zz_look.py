import pytest
from policyengine_core.parameters import Parameter
from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.parameters.gov.economic_assumptions import create_economic_assumption_indices as m
from policyengine_uk import tax_benefit_system as t

CPI = [.022,.035,.043,.027,.023,.011,.001,.011,.028,.023,.017,.006,.04]
RPI = [.018,.008,.016,.007,.047,.006,.020,.024,.032,.026,.022,.003,.059]

def tree(old, bases):
    raw = t.statutory_parameters()
    if old:
        obr = raw.gov.economic_assumptions.yoy_growth.obr
        for s, v in (("consumer_price_index", CPI), ("rpi", RPI)):
            for i, x in enumerate(v):
                y = 2009 + i
                entry = [e for e in getattr(obr, s).values_list if e.instant_str == f"{y}-01-01"]
                assert len(entry) == 1
                entry[0].value = x
    keep = dict(m.INDEX_BASES)
    if not bases:
        m.INDEX_BASES.clear()
    try:
        out, _ = t.process_parameter_tree(raw)
    finally:
        m.INDEX_BASES.update(keep)
    return {p.name + ("#b" if 0 else ""): p for p in out.gov.get_descendants() if isinstance(p, Parameter)}

def diffs(a, b):
    out = {}
    assert set(a) == set(b)
    for n in a:
        days = sorted({e.instant_str for p in (a[n], b[n]) for e in p.values_list if "2010" < e.instant_str < "2100"})
        for d in days:
            x, y = a[n](d), b[n](d)
            if x != y:
                out.setdefault(n, []).append((d, x, y))
    return out

def test_look_fixed_against_main():
    d = diffs(tree(True, False), tree(False, True))
    lines = [f"{n.replace('gov.economic_assumptions.','EA.')}: {len(v)} from {v[0]} to {v[-1]}" for n, v in d.items()]
    late = [f"LATE {n} {x}" for n, v in d.items() for x in v if x[0] >= "2022-01-02"]
    pytest.fail("\n".join(late[:20] + lines))

def test_look_pushed_against_main():
    d = diffs(tree(True, False), tree(False, False))
    rows = []
    for n, v in d.items():
        w = [x for x in v if x[0] >= "2023" and isinstance(x[1], (int, float)) and x[1]]
        if w and "economic_assumptions" not in n:
            k = max(w, key=lambda x: abs(x[2] / x[1] - 1))
            rows.append((abs(k[2] / k[1] - 1), n, k))
    rows.sort(reverse=True)
    pytest.fail(f"{len(rows)}\n" + "\n".join(f"{a:.2e} {n} {k}" for a, n, k in rows[:50]))

@pytest.mark.parametrize("change", [0.03, 1.0, 0.0, -0.05])
def test_look_undated(change):
    p = "gov.economic_assumptions.yoy_growth.obr.consumer_price_index"
    s = Simulation(situation={"people": {"a": {"age": {2026: 40}, "employment_income": {2016: 10000}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}}, scenario=Scenario(parameter_changes={p: change}))
    r = [float(s.calculate("inflation_adjustment", y)[0]) for y in (2015, 2020, 2026, 2030)]
    assert r == pytest.approx([(1 + change) ** (2026 - y) for y in (2015, 2020, 2026, 2030)], rel=2e-5)
