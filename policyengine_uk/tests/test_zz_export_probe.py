import time, warnings
import numpy as np, pandas as pd, pytest
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data.input_dataframe import DATA_YEAR_KEY
from policyengine_uk.tests.test_state_pension_computed_export import *
from policyengine_uk.tests import test_state_pension_computed_export as t

for _n in [n for n in dir() if n.startswith("test_")]:
    del globals()[_n]
warnings.simplefilter("ignore")
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
YEARS = range(2023, 2028)


def situation(reform=None):
    return Simulation(situation={"people": {"p": {"age": {2024: 75}, "gender": {2024: "MALE"},
        "months_since_last_birthday": {2024: 3}, "state_pension_reported": {2024: 8320},
        FLAT_SHARE: {2024: 0.5}, ADDON_BASE: {2024: 75.25}, "state_pension_split_type": {2024: "BASIC"}}},
        "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"], "region": {2024: "LONDON"}}}}, reform=reform)


def frame_of(d):
    return pd.DataFrame({f"{n}__{w}": v for n, ps in d.items() for w, v in ps.items()})


def snapshot(sim, names):
    out = {}
    for y in YEARS:
        for n in names:
            try:
                out[n, y] = np.asarray(sim.calculate(n, y))
            except Exception as e:
                out[n, y] = type(e).__name__
    return out


def differs(a, b):
    if isinstance(a, str) or isinstance(b, str):
        return not (isinstance(a, str) and isinstance(b, str) and a == b)
    if a.dtype.kind in "fiub" and b.dtype.kind in "fiub":
        return not np.allclose(a, b, atol=0.02, rtol=1e-6, equal_nan=True)
    return a.tolist() != b.tolist()


REFORMS = {"none": None, "from2024": AdditionalFromTheYearBeforeSinceTheDataYear, "from2025": AdditionalFromTheYearBefore}


@pytest.mark.parametrize("kind", ["dataset", "situation"])
@pytest.mark.parametrize("reform", list(REFORMS))
@pytest.mark.parametrize("first", [(ADDON, 2024), (BASIC, 2026), ("household_net_income", 2024)])
def test_every_variable(kind, reform, first):
    ref = REFORMS[reform]
    sim = native_simulation(reform=ref) if kind == "dataset" else situation(ref)
    cls = Microsimulation if kind == "dataset" else Simulation
    sim.calculate(*first)
    dic = frame_of(sim.to_input_dict(include_computed_variables=True))
    core = frame_of(CoreSimulation.to_input_dict(sim, include_computed_variables=True))
    frm = sim.to_input_dataframe(include_computed_variables=True)
    sim.calculate("household_net_income", 2025)
    names = [v for v in sim.get_known_variables() if sim.tax_benefit_system.variables[v].definition_period == "year"]
    names = list(dict.fromkeys([*COMPONENTS, "state_pension", *names]))
    want = snapshot(sim, names)
    line = []
    for label, f in (("dict", dic), ("core", core), ("frame", frm)):
        try:
            got = snapshot(cls(dataset=f, reform=ref), names)
            bad = [k for k in want if differs(want[k], got[k])]
            pen = [f"{n[:3]}{y}:{want[n, y]}/{got[n, y]}" for n, y in bad if n in COMPONENTS or n == "state_pension"]
            by = {y: sum(1 for _, z in bad if z == y) for y in YEARS}
            line.append(f"{label} {by} pen{pen[:4]} {[n for n, y in bad if y == first[1]][:5]}")
        except Exception as e:
            line.append(f"{label} RAISED {type(e).__name__} {str(e)[:80]}")
    pytest.fail(f"{kind} {reform} {first} n={len(names)} added={len(dic.columns) - len(core.columns)} | " + " | ".join(line), pytrace=False)


def test_odd_periods_and_times():
    out = []
    for when in ("year:2024-04", "1990", "2010", "2050", "year:2024:2", "2060"):
        for ex in ("to_input_dict", "to_input_dataframe"):
            sim = native_simulation(weighted=False)
            sim.set_input(ADDON, when, [100])
            try:
                CoreSimulation.to_input_dict(sim, include_computed_variables=True)
                c = "ok"
            except Exception as e:
                c = type(e).__name__
            try:
                r = getattr(sim, ex)(include_computed_variables=True)
                o = "ok"
            except Exception as e:
                o = type(e).__name__ + str(e)[:60]
            out.append(f"{when} {ex[9:13]} core={c} ours={o}")
    sim = native_simulation()
    sim.calculate(ADDON, 2024)
    for flag in (True, False):
        s = time.time(); sim.clone(clone_tax_benefit_system=flag); out.append(f"clone {flag} {time.time() - s:.2f}s")
    s = time.time(); sim.to_input_dict(include_computed_variables=True); out.append(f"dict {time.time() - s:.2f}s")
    s = time.time(); CoreSimulation.to_input_dict(sim, include_computed_variables=True); out.append(f"core {time.time() - s:.2f}s")
    pytest.fail(" ; ".join(out[:7]) + "\nE2 " + " ; ".join(out[7:]), pytrace=False)


def test_moved_year_on_main_too():
    """the caller's own calculation of the additional pension stores 2023"""
    ref = AdditionalFromTheYearBeforeSinceTheDataYear
    sim = native_simulation(reform=ref)
    sim.calculate(ADDON, 2024)
    core = frame_of(CoreSimulation.to_input_dict(sim, include_computed_variables=True))
    dic = frame_of(sim.to_input_dict(include_computed_variables=True))
    out = []
    marked = dic.copy(); marked.attrs[DATA_YEAR_KEY] = 2024
    for label, f in (("core", core), ("dict", dic), ("marked", marked)):
        m = Microsimulation(dataset=f, reform=ref)
        out.append(f"{label} {min(m.dataset.years)} {[round(float(np.asarray(m.calculate('state_pension', y))[0]), 2) for y in YEARS]}")
    out.append(f"orig {[round(float(np.asarray(sim.calculate('state_pension', y))[0]), 2) for y in YEARS]}")
    # without any reform: 2023 calculated by the caller
    sim = native_simulation()
    sim.calculate("household_net_income", 2023)
    for label, f in (("core", frame_of(CoreSimulation.to_input_dict(sim, include_computed_variables=True))), ("dict", frame_of(sim.to_input_dict(include_computed_variables=True)))):
        m = Microsimulation(dataset=f)
        out.append(f"noref {label} {min(m.dataset.years)} {[round(float(np.asarray(m.calculate('state_pension', y))[0]), 2) for y in YEARS]}")
    out.append(f"orig {[round(float(np.asarray(sim.calculate('state_pension', y))[0]), 2) for y in YEARS]}")
    pytest.fail(" ; ".join(out), pytrace=False)
