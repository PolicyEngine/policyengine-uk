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
YEARS = (2024, 2025, 2026, 2027)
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
    ("none", (ADDON, 2024), True, False), ("none", (BASIC, 2025), True, False),
    ("none", ("overlapping_state_pension", 2024), True, False), ("none", ("carers_allowance", 2026), True, True),
    ("none", (NEW, 2026), True, True), ("none", (ADDON, 2026), True, True), ("none", (BASIC, 2023), True, False),
    ("none", (NEW, 2024), False, False), ("none", (ADDON, 2026), False, True),
    ("rate200", (ADDON, 2024), True, False), ("rate200", (NEW, 2025), True, False),
    ("up10", (BASIC, 2024), True, False), ("abolish", (ADDON, 2025), True, False),
    ("nsp_off", (NEW, 2025), True, False), ("none", ("household_net_income", 2025), True, True),
]


@pytest.mark.parametrize("case", range(len(CASES)))
def test_crowd(case):
    ref, first, split, assessed = CASES[case]
    sim = crowd(REF[ref], split, assessed)
    sim.calculate(*first)
    core = declared(t.as_frame(CoreSimulation.to_input_dict(sim, include_computed_variables=True)))
    dic = declared(t.dictionary_frame(sim)); frm = t.computed_frame(sim)
    names = [v for v in sim.tax_benefit_system.variables if sim.tax_benefit_system.variables[v].definition_period == "year"]
    names = [*t.COMPONENTS, "state_pension", *t.OVERLAPS, *names]
    want = snap(sim, names)
    line = [f"{ref} {first} split={split} assessed={assessed} n={len(names)} added={sorted(set(dic)-set(core))}"]
    for label, f in (("core", core), ("dict", dic), ("frame", frm)):
        m = Microsimulation(dataset=f, reform=REF[ref])
        b = bad(want, snap(m, names))
        line.append(f"  {label}: {len(b)} {b[:7]}")
        if b and label != "core":
            k = b[0]
            line.append(f"    want {want[k]} got {np.asarray(m.calculate(*k))}"[:380])
        if label == "frame":
            # second generation, a different first calculation
            m = Microsimulation(dataset=f, reform=REF[ref]); m.calculate(BASIC, 2027)
            g = Microsimulation(dataset=t.computed_frame(m), reform=REF[ref])
            b = bad(want, snap(g, [*t.COMPONENTS, "state_pension", *t.OVERLAPS, "carers_allowance", "carer_support_payment", "household_net_income"]) | {})if False else None
            sub = [*t.COMPONENTS, "state_pension", *t.OVERLAPS, "carers_allowance", "carer_support_payment", "household_net_income"]
            got = snap(g, sub); w = {k: want[k] for k in got}
            line.append(f"  second: {len(bad(w, got))} {bad(w, got)[:5]}")
    pytest.fail("\n".join(line), pytrace=False)


def test_reviewer_households():
    out = []
    ref = t.AdditionalFromTheYearBeforeSinceTheDataYear
    for ex in t.EXPORTS:
        s = t.native_simulation(reform=ref); s.calculate(BASIC, 2024); e = ex(s)
        m = Microsimulation(dataset=e, reform=ref)
        out.append(f"P1a {ex.__name__} first year {min(m.dataset.years)} {[float(t.values(m, 'state_pension', y)[0]) for y in (2024, 2025)]}")
        s = t.native_simulation(); s.opt_out_cache = True
        s.tax_benefit_system.cache_blacklist = [BASIC]
        s.calculate(ADDON, 2024); e = ex(s); s.tax_benefit_system.cache_blacklist = None; s.opt_out_cache = False
        m = Microsimulation(dataset=e)
        out.append(f"P1b {ex.__name__} {[float(t.values(m, n)[0]) for n in (*t.COMPONENTS, 'state_pension')]}")
        # everything of the pension out of the cache, but one part
        s = t.native_simulation(); s.opt_out_cache = True
        s.tax_benefit_system.cache_blacklist = [BASIC, NEW, *t.OVERLAPS, "state_pension", "state_pension_type"]
        s.calculate(ADDON, 2024); e = ex(s); s.tax_benefit_system.cache_blacklist = None; s.opt_out_cache = False
        m = Microsimulation(dataset=e)
        out.append(f"P1b all {ex.__name__} {[float(t.values(m, n)[0]) for n in (*t.COMPONENTS, 'state_pension', *t.OVERLAPS)]}")
    s = t.native_simulation(); s.calculate(ADDON, 2024)
    out.append(f"P2 frame {t.values(Microsimulation(dataset=s.to_input_dataframe()), 'state_pension')} dict {t.values(Microsimulation(dataset=t.as_frame(s.to_input_dict())), 'state_pension')}")
    # the draft's sentence on a year before the data
    for first in (("household_net_income", 2023), (BASIC, 2023)):
        for also in (None, (BASIC, 2024)):
            s = t.native_simulation(); s.calculate(*first)
            if also: s.calculate(*also)
            m = Microsimulation(dataset=t.dictionary_frame(s))
            out.append(f"early {first} {also} {[round(float(t.values(m, 'state_pension', y)[0]), 2) for y in (2023, 2024, 2025)]}")
    # carer
    d = lambda: None
    for lab, reg in (("CA", "LONDON"), ("CSP", "SCOTLAND")):
        s = crowd(); s.calculate(ADDON, 2024)
        core = Microsimulation(dataset=declared(t.as_frame(CoreSimulation.to_input_dict(s, include_computed_variables=True))))
        cf = CoreSimulation.to_input_dataframe(s, include_computed_variables=True)
        new = Microsimulation(dataset=t.dictionary_frame(s))
        for n in ("carers_allowance", "carer_support_payment"):
            out.append(f"{n} orig {np.round(t.values(s, n), 1)} core-dict {np.round(t.values(core, n), 1)} new {np.round(t.values(new, n), 1)}")
        break
    pytest.fail("\n".join(out), pytrace=False)


def test_edges():
    out = []
    def tryit(label, make):
        for nm, f in (("core", lambda s: CoreSimulation.to_input_dict(s, include_computed_variables=True)), ("dict", t.dictionary_frame), ("frame", t.computed_frame)):
            try:
                s = make(); r = f(s); o = f"ok {len([c for c in t.cells(r) if c.split('__')[0] in (*t.COMPONENTS, *t.OVERLAPS)])}"
            except Exception as e:
                o = f"{type(e).__name__}: {str(e)[:90]}"
            out.append(f"{label} {nm}: {o}")
    def assessed_2025():
        s = t.native_simulation(); s.set_input("state_pension_use_assessed_category_d", 2025, [True])
        s.set_input("category_d_state_pension_assessed_conditions_met", 2025, [True]); s.calculate(BASIC, 2025); return s
    tryit("assessed2025", assessed_2025)
    def y(year, split=True):
        def f():
            s = t.native_simulation(weighted=False, split=split); s.set_input(ADDON, year, [100]); return s
        return f
    for yr in (1950, 2009, 2010, 2060, 2100, 2200):
        tryit(str(yr), y(yr))
    def weighted_early():
        s = t.native_simulation(); s.set_input(ADDON, 1990, [100]); return s
    tryit("weighted1990", weighted_early)
    def half():
        s = t.native_simulation(split=False); s.set_input(t.FLAT_SHARE, 2024, [0.5]); s.set_input(BASIC, 2024, [500]); return s
    tryit("half split + supplied part", half)
    def ro():
        s = t.native_simulation(); s.calculate(ADDON, 2024); s.make_read_only(); return s
    tryit("read only", ro)
    def base():
        s = t.native_simulation(reform=REF["rate200"]).baseline; s.drop_computed_arrays(); s.calculate(ADDON, 2024); return s
    tryit("baseline", base)
    def sub():
        s = t.native_simulation(mixed=True); s.calculate(ADDON, 2024); return s.subsample(1, seed="x") or s
    tryit("subsample", sub)
    def spring():
        s = t.native_simulation(weighted=False); s.set_input(ADDON, "year:2024-04", [100]); return s
    tryit("april year", spring)
    s = t.native_simulation(); s.calculate(ADDON, 2024)
    for ex in t.EXPORTS:
        f = ex(s); g = ex(s); out.append(f"dtypes {ex.__name__} { {c: str(f[c].dtype) for c in f if c.split('__')[0] in (*t.COMPONENTS, *t.OVERLAPS)} } again same {f.equals(g)}")
    pytest.fail("\n".join(out), pytrace=False)


def test_big_time():
    import tracemalloc
    n = 20000
    s = Microsimulation(dataset=year_dataset([pensioner(75, 160)] * n, 2024, person_inputs={t.FLAT_SHARE: 0.5, t.ADDON_BASE: 75.25, "state_pension_split_type": "BASIC"}))
    s.calculate("household_net_income", 2024); s.calculate(ADDON, 2025)
    a = time.time(); CoreSimulation.to_input_dict(s, include_computed_variables=True); b = time.time()
    s.to_input_dict(include_computed_variables=True); c = time.time()
    pytest.fail(f"20000 people core {b-a:.1f}s ours {c-b:.1f}s", pytrace=False)
