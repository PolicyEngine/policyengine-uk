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


def test_d_where():
    import traceback
    out = []
    for dy, y, age in ((2005, 2012, 75), (2009, 2012, 75), (2012, 2020, 66), (2015, 2020, 66), (2015, 2020, 62), (2015, 2024, 60), (2010, 2012, 75)):
        step = ""
        try:
            step = "build"; s = Simulation(dataset=UKMultiYearDataset(datasets=[year_dataset([pensioner(age, 60)], dy)]))
            step = "drop"; s.drop_computed_arrays()
            step = "set"; s.set_input(BASIC, y, [1000])
            for n in ("state_pension_type", NEW, ADDON):
                step = n
                try: out.append(f"{dy} {y} {age} {n} {np.asarray(s.calculate(n, y))}")
                except Exception as e: out.append(f"{dy} {y} {age} {n}: {e}")
            for ex in EX:
                step = ex.__name__; out.append(f"{dy} {y} {step} " + str(sorted(c for c in ex(s) if c.split("__")[0] in C)))
        except Exception as e:
            fr = [f"{x.filename.split('/')[-1]}:{x.lineno}:{x.name}" for x in traceback.extract_tb(e.__traceback__)]
            out.append(f"{dy} {y} {age} at {step}: {str(e)[:90]} {fr[-7:]}")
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
            f = f if age >= 66 else 0.0; people.append((age, w, f, net - f * rate)); types.append("BASIC" if basic else "NEW" if age >= 66 else "NONE")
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
