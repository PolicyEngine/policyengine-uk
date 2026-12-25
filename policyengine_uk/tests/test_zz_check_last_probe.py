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


MIX = ((75, 160, .5, 75.25), (85, 200.25, .75, 72.875), (85, 160.25, .5, 75.25), (70, 100, .2, 59.78 - 13.68), (40, 0, 0, 0), (75, 60, .1, 43.05), (85, 60.25, .1, 43.05))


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
                    a, b = [[v(k, n) for n in SHOW] + [v(k, OV[0], 2024)] for k in (s, m)]
                    return f"data year {min(m.dataset.years)} " + ("same" if a == b else " ".join(f"{n[:9]} {p}->{q}" for n, p, q in zip(SHOW, a, b) if p != q))
                run(out, f"{ex.__name__} {len(first)} declared={declared}", f)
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



def test_f_no_export_changes():
    from policyengine_uk.utils import state_pension as u
    from policyengine_uk.variables.gov.dwp import overlapping_state_pension as o
    new = o.state_pension_cap_components
    def old(person, period, parameters):
        report = u._report(person, period)
        return tuple(np.asarray(u._cap_component(person, period, parameters, report, c), dtype=np.float32) for c in range(3))
    zero = {"gov.dwp.state_pension.basic_state_pension.amount": {"2024-01-01.2100-12-31": 0}}
    high = {"gov.dwp.state_pension.basic_state_pension.amount": {"2024-01-01.2100-12-31": 200}}
    cut = {"gov.abolitions.additional_state_pension": True}
    rng = np.random.default_rng(3241); out = []; n = split = 0
    for draw in range(12):
        people, types = [], []
        for _ in range(12):
            age = int(rng.choice([40, 66, 70, 75, 79, 80, 85, 95])); w = float(rng.choice([0, 0.01, 0.25, 0.3, 60, 169.5, 169.51, 185, 221.2, 300]))
            basic = age >= 75; rate = 169.5 if basic else 221.2; net = max(w - (.25 if age >= 80 and w else 0), 0); f = float(rng.uniform(0, min(net, rate) / rate))
            people.append((age, w, f, net - f * rate)); types.append("BASIC" if basic else "NEW" if age >= 66 else "NONE")
        for reform in (None, zero, high, cut):
            for sup in (None, BASIC, ADDON):
                got = []
                for g in (old, new):
                    o.state_pension_cap_components = g
                    try:
                        s = sim(people, reform=reform, types=types)
                        if sup: s.set_input(sup, 2025, rng.choice([0, 1000], 12) * 0 + 500)
                        got.append([np.asarray(s.calculate(x, y)) for y in (2024, 2025, 2027) for x in OV])
                        used = int(np.asarray(s.calculate("state_pension_uses_split", 2024)).sum())
                    finally: o.state_pension_cap_components = new
                n += 1; split += used
                if not all(np.array_equal(a, b) for a, b in zip(*got)): out.append(f"differs {draw} {reform} {sup}")
    pytest.fail(f"{n} cases, {split} people using a split, differences: {out[:5]}", pytrace=False)
