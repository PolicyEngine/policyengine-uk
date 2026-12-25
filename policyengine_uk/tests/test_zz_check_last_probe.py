import warnings
import numpy as np, pandas as pd, pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset
from policyengine_uk.data.input_dataframe import DATA_YEAR_KEY
from policyengine_uk.model_api import YEAR, Person, Variable
from policyengine_uk.tests.test_state_pension_components import year_dataset
from policyengine_uk.tests.test_state_pension_legal_split import pensioner

warnings.simplefilter("ignore")
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
BASIC, NEW, ADDON = C = ("basic_state_pension", "new_state_pension", "additional_state_pension")
OV = ("overlapping_state_pension", "carer_support_payment_overlapping_state_pension")
SHOW = (*C, "state_pension", *OV, "carers_allowance")
v = lambda s, n, y=2024: np.round(np.asarray(s.calculate(n, y), dtype=float), 2).tolist()


def sim(people=((75, 160, .5, 75.25),), reform=None, ca=4000, cls=Microsimulation, regions=None, types="BASIC"):
    d = year_dataset([pensioner(a, w) for a, w, _, _ in people], 2024, person_inputs={
        "state_pension_flat_share": [p[2] for p in people], "state_pension_addon_weekly_base": [p[3] for p in people],
        "state_pension_split_type": types})
    if regions: d.household = d.household.assign(region=regions)
    s = cls(dataset=UKMultiYearDataset(datasets=[d]), reform=reform); s.drop_computed_arrays()
    if ca is not None: s.set_input("carers_allowance_pre_overlap", 2024, [ca] * len(people))
    return s


def frame(s): return s.to_input_dataframe(include_computed_variables=True)
def dic(s):
    d = s.to_input_dict(include_computed_variables=True)
    return pd.DataFrame({f"{n}__{w}": a for n, p in d.items() for w, a in p.items()})
EX = (frame, dic)


def additional(f):
    class additional_state_pension(Variable):
        value_type = float; entity = Person; definition_period = YEAR
        def formula(person, period, parameters): return f(person, period, parameters)
    class R(Reform):
        def apply(self): self.update_variable(additional_state_pension)
    return R


def run(out, label, f):
    try: out.append(f"{label}: {f()}")
    except Exception as e: out.append(f"{label}: {type(e).__name__} {str(e)[:160]}")


MIX = ((75, 160, .5, 75.25), (85, 200.25, .75, 72.875), (85, 160.25, .5, 75.25), (70, 100, .2, 59.78 - 13.68), (40, 0, 0, 0))


def test_a_reviewer():
    out = []
    for ex in EX:
        def named():
            r = additional(lambda p, t, q: p.simulation.get_branch("scenario").calculate("employment_income", t))
            s = sim(reform=r); s.get_branch("scenario").set_input("employment_income", 2024, [1000]); s.calculate(BASIC, 2024)
            m = Microsimulation(dataset=ex(s), reform=r); return [v(m, n) for n in (*C, "state_pension")], [v(s, n) for n in (*C, "state_pension")]
        run(out, f"P1 {ex.__name__}", named)
        def abolish():
            s = sim(); s.calculate(ADDON, 2024); m = Microsimulation(dataset=ex(s), reform={"gov.contrib.abolish_state_pension": True}); return [v(m, n) for n in SHOW]
        run(out, f"P2 abolish {ex.__name__}", abolish)
        def boom(p, t, q): raise TypeError("fault in reform")
        def early():
            s = Simulation(dataset=UKMultiYearDataset(datasets=[year_dataset([pensioner(75, 160)], 2024)]), reform=additional(boom)); s.set_input(BASIC, 1990, [1000]); s.set_input(NEW, 1990, [0]); return sorted(c for c in ex(s) if "1990" in c)
        run(out, f"P2 1990 {ex.__name__}", early)
        for a in ("state_pension_addon_weekly_base", "state_pension_flat_share"):
            for sup in (None, ADDON, BASIC):
                def missing():
                    s = sim(); s.delete_arrays(a, 2024)
                    if sup: s.set_input(sup, 2024, [1000])
                    return v(s, NEW)
                if ex is frame: run(out, f"P3 without {a[14:]} supplied {sup}", missing)
    pytest.fail("\n".join(out), pytrace=False)


def test_b_year_before():
    out = []
    for ex in EX:
        for first in ((ADDON,), C):
            for declared in (False, True):
                def f():
                    s = sim(MIX); s.calculate("is_SP_age", 2023)
                    for n in first: s.calculate(n, 2024)
                    x = ex(s)
                    if declared: x.attrs[DATA_YEAR_KEY] = 2024
                    m = Microsimulation(dataset=x)
                    a, b = [[v(k, n) for n in SHOW] for k in (s, m)]
                    return f"data year {min(m.dataset.years)} " + ("same" if a == b else " ".join(f"{n[:9]} {p}->{q}" for n, p, q in zip(SHOW, a, b) if p != q))
                run(out, f"{ex.__name__} {len(first)} declared={declared}", f)
    pytest.fail("\n".join(out), pytrace=False)


def test_c_baseline():
    out = []
    held = lambda k: {n: set(map(str, k.get_holder(n).get_known_periods())) for n in k.tax_benefit_system.variables}
    for ex in EX:
        for where in ("root", "branch", "baseline branch"):
            def f():
                def g(p, t, q):
                    k = p.simulation.get_branch("baseline") if where == "baseline branch" else p.simulation.baseline
                    return k.calculate("employment_income", t) * k.calculate("is_SP_age", t)
                s = root = sim(reform=additional(g), ca=None)
                s.baseline.set_input("employment_income", 2024, [700])
                if where == "branch": s = s.get_branch("b")
                s.calculate(BASIC, 2024); before = held(root.baseline); br = sorted(root.branches)
                x = ex(s); after = held(root.baseline)
                return x[f"{ADDON}__2024"].tolist(), "baseline gained", {n: after[n] - before[n] for n in after if after[n] != before[n]}, br, sorted(root.branches)
            run(out, f"{ex.__name__} {where}", f)
    pytest.fail("\n".join(out), pytrace=False)


def test_d_early_data_year():
    out = []
    for ex in EX:
        for years, dy in (((2005, 2012), 2005), ((2012,), 2005), ((2005, 2024), 2024), ((2012,), 2009), ((2024,), 1990)):
            def f():
                s = Simulation(dataset=UKMultiYearDataset(datasets=[year_dataset([pensioner(75, 60)], dy)]))
                s.drop_computed_arrays()
                for y in years: s.set_input(BASIC, y, [1000])
                return sorted(c for c in ex(s) if c.split("__")[0] in C)
            run(out, f"{ex.__name__} supplied {years} data {dy}", f)
        def h():
            s = Simulation(situation={"people": {"a": {"age": {"2005": 75, "2012": 82}, BASIC: {"2005": 1000, "2012": 1000}}}})
            return sorted(c for c in ex(s) if c.split("__")[0] in C)
        run(out, f"{ex.__name__} situation", h)
    pytest.fail("\n".join(out), pytrace=False)


def test_e_people_nations_years_reforms():
    out = []
    rate = {"gov.dwp.state_pension.basic_state_pension.amount": {"2024-01-01.2100-12-31": 200}}
    regions = ["SCOTLAND", "WALES", "NORTHERN_IRELAND", "LONDON", "SCOTLAND"]
    for ex in EX:
        for first in (ADDON, "state_pension_uses_split", OV[0]):
            for reform in (None, rate):
                for y in (2024, 2025, 2028):
                    def f():
                        s = sim(MIX, reform=reform, regions=regions); s.calculate(first, y)
                        if first == OV[0]: s.set_input("age", 2024, np.array([75, 85, 85, 70, 40]))
                        x = ex(s); x.attrs[DATA_YEAR_KEY] = 2024
                        m = Microsimulation(dataset=x, reform=reform)
                        bad = [f"{z} {n[:9]} {p}->{q}" for z in range(2023, 2030) for n in SHOW for p, q in [(v(s, n, z), v(m, n, z))] if not np.allclose(p, q, atol=.02)]
                        return "same" if not bad else bad[:4]
                    run(out, f"{ex.__name__} {first[:12]} {'rate' if reform else 'law'} {y}", f)
        def later():
            s = sim(MIX); s.calculate(ADDON, 2024); a = Microsimulation(dataset=ex(s), reform=rate); b = Microsimulation(dataset=s.to_input_dataframe(), reform=rate)
            return " ".join(f"{n[:9]} {v(a, n)} anew {v(b, n)}" for n in SHOW[3:])
        run(out, f"{ex.__name__} rate reform after reload", later)
        def report():
            s = sim(MIX); s.calculate(ADDON, 2024); a = Microsimulation(dataset=ex(s)); a.set_input("state_pension_reported", 2024, np.zeros(5))
            return " ".join(f"{n[:9]} {v(a, n)}" for n in SHOW)
        run(out, f"{ex.__name__} report set to 0 after reload", report)
    pytest.fail("\n".join(out), pytrace=False)
