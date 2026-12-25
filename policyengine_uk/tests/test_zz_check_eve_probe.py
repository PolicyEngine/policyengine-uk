import warnings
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
v = lambda s, n, y=2024: np.round(t.values(s, n, y), 2).tolist()


def core_dict(s):
    return t.as_frame(CoreSimulation.to_input_dict(s, include_computed_variables=True))


def core_frame(s):
    return CoreSimulation.to_input_dataframe(s, include_computed_variables=True)


def carers():
    d = year_dataset([pensioner(75, 60)] * 4, 2024, person_inputs={
        t.FLAT_SHARE: 0.1, t.ADDON_BASE: 60 - 16.95, "state_pension_split_type": "BASIC",
        "care_hours": 35, "would_claim_carers_allowance": True})
    d.household = d.household.assign(region=["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
    s = Microsimulation(dataset=UKMultiYearDataset(datasets=[d])); s.drop_computed_arrays(); return s


def test_carers():
    out = []
    for first in ((ADDON,), t.COMPONENTS):
        for y in (2024, 2026):
            for lab, ex in (("core dict", core_dict), ("core frame", core_frame), ("dict", t.dictionary_frame), ("frame", t.computed_frame)):
                s = carers()
                for n in first: s.calculate(n, y)
                m = Microsimulation(dataset=ex(s).copy())
                out.append(f"{len(first)} {y} {lab}: " + " | ".join(f"{n[:22]} {v(s, n, y)} -> {v(m, n, y)}" for n in ("overlapping_state_pension", "carers_allowance", "carer_support_payment", "state_pension")))
    pytest.fail("\n".join(out), pytrace=False)


def test_odd_amounts():
    out = []
    def go(label, make, first, years=(2024, 2025, 2026), cls=Microsimulation, reform=None):
        for ex in t.EXPORTS:
            try:
                s = make(); s.calculate(*first); f = ex(s); f.attrs[DATA_YEAR_KEY] = 2024
                m = cls(dataset=f, reform=reform)
                a = [[v(s, n, y) for n in (*t.COMPONENTS, "state_pension", *t.OVERLAPS)] for y in years]
                b = [[v(m, n, y) for n in (*t.COMPONENTS, "state_pension", *t.OVERLAPS)] for y in years]
                out.append(f"{label} {ex.__name__} same={a == b} {a[0]}" + ("" if a == b else f" GOT {b} WANT {a}"))
            except Exception as e:
                out.append(f"{label} {ex.__name__} {type(e).__name__} {str(e)[:120]}")
    for w in (0, -10, 0.01, 169.5, 169.49, 169.51, 1e6):
        go(f"report {w}", lambda: Microsimulation(dataset=UKMultiYearDataset(datasets=[year_dataset([pensioner(75, w)], 2024)])), (ADDON, 2024))
    def neg():
        s = t.native_simulation(); s.set_input(ADDON, 2024, [-50]); return s
    go("negative supplied addon", neg, (NEW, 2024))
    def zero():
        s = t.native_simulation(); s.set_input(BASIC, 2024, [0]); return s
    go("zero supplied basic", zero, (NEW, 2024))
    def later():
        s = t.native_simulation(); s.set_input(BASIC, 2026, [123]); return s
    go("supplied basic 2026 only", later, (ADDON, 2024))
    def total():
        s = t.native_simulation(); s.set_input("state_pension", 2024, [777]); return s
    go("supplied total", total, (ADDON, 2024))
    def multi():
        ds = [year_dataset([pensioner(75, w)], y, person_inputs={t.FLAT_SHARE: 0.5, t.ADDON_BASE: a, "state_pension_split_type": "BASIC"}) for y, w, a in ((2024, 160, 75.25), (2025, 170, 80), (2026, 175, 80))]
        return Microsimulation(dataset=UKMultiYearDataset(datasets=ds))
    go("three data years", multi, (ADDON, 2025))
    def branch():
        return t.native_simulation().get_branch("b").get_branch("c")
    go("nested branch", branch, (ADDON, 2025))
    def clone():
        return t.native_simulation().clone()
    go("clone", clone, (ADDON, 2025))
    # a source with a lone component for several years, one unstored for all
    def unst():
        s = t.native_simulation(); s.opt_out_cache = True; s.tax_benefit_system.cache_blacklist = [NEW, BASIC]
        for y in (2024, 2025, 2026): s.calculate(ADDON, y)
        return s
    go("unstored, three years", unst, (ADDON, 2026))
    # clone's store
    s = t.native_simulation(); s.calculate(ADDON, 2024); before = t.stored_periods(s); keys = set(s._user_input_keys)
    t.computed_frame(s); mid = t.stored_periods(s); s.to_input_dict(include_computed_variables=True)
    diff = {k: sorted(map(str, mid[k] - before[k])) for k in mid if mid[k] != before[k]}
    core = t.native_simulation(); core.calculate(ADDON, 2024); core_frame(core); cs = t.stored_periods(core)
    out.append(f"stored by frame export {list(diff)[:6]} same as core's {cs == mid} keys same {keys == s._user_input_keys}")
    s.set_input("state_pension_reported", 2024, [5200]); out.append(f"after export, changed input: {v(s, 'state_pension')}")
    pytest.fail("\n".join(out), pytrace=False)
