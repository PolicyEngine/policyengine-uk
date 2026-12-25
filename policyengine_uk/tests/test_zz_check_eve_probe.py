import copy, time, warnings
import numpy as np, pandas as pd, pytest
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset
from policyengine_uk.data.input_dataframe import DATA_YEAR_KEY
from policyengine_uk.tests.test_state_pension_components import year_dataset
from policyengine_uk.tests.test_state_pension_legal_split import pensioner
from policyengine_uk.tests import test_state_pension_computed_export as t

warnings.simplefilter("ignore")
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
BASIC, NEW, ADDON = t.COMPONENTS
YEARS = (2024, 2026)
SB, SN = 169.50, 221.20


def crowd(reform=None, split=True, assessed=False):
    # age, weekly, male, share, addon, type, region
    rows = [
        (75, 160, True, 0.5, 75.25, "BASIC", "LONDON"),
        (75, 200, True, 0.75, 72.875, "BASIC", "SCOTLAND"),
        (72, 169.50, False, 1.0, 0.0, "BASIC", "WALES"),
        (70, 221.20, True, 0.5, 110.60, "NEW", "SCOTLAND"),
        (68, 250, False, 0.8, 250 - 0.8 * SN, "NEW", "NORTHERN_IRELAND"),
        (85, 160.25, True, 0.4, 160 - 0.4 * SB, "BASIC", "SCOTLAND"),
        (60, 100, True, 0.0, 100.0, "NONE", "LONDON"),
        (76, 0, False, 0.0, 0.0, "BASIC", "LONDON"),
        (77, 120, True, 0.5, 5.0, "BASIC", "LONDON"),  # doesn't add up
        (78, 90, False, 0.0, 0.0, "NOT_SUPPLIED", "WALES"),
        (45, 0, True, 0.0, 0.0, "NONE", "SCOTLAND"),
    ]
    n = len(rows)
    inputs = {"care_hours": 35, "would_claim_carers_allowance": True,
              "employment_income": [0, 1000, 0, 0, 5000, 0, 9000, 0, 0, 0, 30000]}
    if split:
        inputs |= {t.FLAT_SHARE: [r[3] for r in rows], t.ADDON_BASE: [r[4] for r in rows],
                   "state_pension_split_type": [r[5] for r in rows]}
    d = year_dataset([pensioner(r[0], r[1], r[2]) for r in rows], 2024, person_inputs=inputs)
    # three couples: (0,1) (5,7) (9,10)
    p = d.person.copy()
    ids = np.arange(n); ids[1] = 0; ids[7] = 5; ids[10] = 9
    p["person_benunit_id"] = ids; p["person_household_id"] = ids
    keep = np.unique(ids)
    d.person = p
    d.benunit = d.benunit[d.benunit.benunit_id.isin(keep)].reset_index(drop=True)
    d.household = d.household.assign(region=[r[6] for r in rows], rent=5000.0, tenure_type="RENT_PRIVATELY")
    d.household = d.household[d.household.household_id.isin(keep)].reset_index(drop=True)
    sim = Microsimulation(dataset=UKMultiYearDataset(datasets=[d]), reform=reform)
    if assessed:
        a = np.zeros(n, bool); a[[5]] = True
        for name in ("state_pension_use_assessed_category_d", "category_d_state_pension_assessed_conditions_met"):
            sim.set_input(name, 2026, a)
        sim.set_input("category_d_state_pension_assessed_basic", 2026, a * 2600.0)
    sim.drop_computed_arrays()
    return sim


def snap(sim, names, years=YEARS):
    out = {}
    for y in years:
        for n in names:
            try:
                out[n, y] = np.asarray(sim.calculate(n, y))
            except Exception as e:
                out[n, y] = type(e).__name__
    return out


def bad(a, b):
    r = []
    for k in a:
        x, y = a[k], b[k]
        if isinstance(x, str) or isinstance(y, str):
            same = isinstance(x, str) and isinstance(y, str) and x == y
        elif x.dtype.kind in "fiub" and y.dtype.kind in "fiub":
            same = x.shape == y.shape and np.allclose(x, y, atol=0.02, rtol=1e-6, equal_nan=True)
        else:
            same = x.tolist() == y.tolist()
        if not same:
            r.append(k)
    return r


def declared(frame):
    frame.attrs[DATA_YEAR_KEY] = 2024
    return frame


REF = {
    "none": None,
    "rate200": {"gov.dwp.state_pension.basic_state_pension.amount": {"2024-01-01.2100-12-31": 200}},
    "up10": {"gov.contrib.cec.state_pension_increase": 0.1},
    "abolish": {"gov.contrib.abolish_state_pension": True},
    "nsp_off": {"gov.dwp.state_pension.new_state_pension.active": {"2025-01-01.2100-12-31": False}},
}
CASES = [
    ("none", (ADDON, 2024), True, False), ("none", (NEW, 2026), True, True),
    ("none", ("overlapping_state_pension", 2024), True, False), ("none", (ADDON, 2026), False, True),
    ("rate200", (ADDON, 2024), True, False), ("up10", (BASIC, 2024), True, False),
    ("abolish", (ADDON, 2026), True, False), ("nsp_off", (NEW, 2026), True, False),
]


@pytest.mark.parametrize("case", range(len(CASES)))
def test_crowd(case):
    ref, first, split, assessed = CASES[case]
    sim = crowd(REF[ref], split, assessed)
    sim.calculate(*first)
    core = declared(t.as_frame(CoreSimulation.to_input_dict(sim, include_computed_variables=True)))
    dic = declared(t.dictionary_frame(sim)); frm = t.computed_frame(sim)
    names = [v for v in sim.tax_benefit_system.variables if sim.tax_benefit_system.variables[v].definition_period == "year"
             and not any(w in v for w in ("marginal", "mtr", "response", "elasticity", "relative_"))]
    names = [*t.COMPONENTS, "state_pension", *t.OVERLAPS, *names]
    began = time.time(); want = snap(sim, names); took = time.time() - began
    line = [f"{ref} {first} split={split} assessed={assessed} n={len(names)} {took:.0f}s added={sorted(set(dic)-set(core))}"]
    for label, f in (("dict", dic), ("frame", frm)):
        m = Microsimulation(dataset=f, reform=REF[ref])
        b = bad(want, snap(m, names))
        line.append(f"  {label}: {len(b)} {b[:7]}")
        if b and label != "core":
            k = b[0]
            line.append(f"    want {want[k]} got {np.asarray(m.calculate(*k))}"[:380])
        if label == "frame":
            # second generation, a different first calculation
            m = Microsimulation(dataset=f, reform=REF[ref]); m.calculate(BASIC, 2026)
            g = Microsimulation(dataset=t.computed_frame(m), reform=REF[ref])
            sub = [*t.COMPONENTS, "state_pension", *t.OVERLAPS, "carers_allowance", "carer_support_payment", "household_net_income"]
            got = snap(g, sub); w = {k: want[k] for k in got}
            line.append(f"  second: {len(bad(w, got))} {bad(w, got)[:5]}")
    pytest.fail("\n".join(line), pytrace=False)


