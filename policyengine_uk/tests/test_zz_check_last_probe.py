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


def diff(a, b, years=(2024, 2025, 2028), names=SHOW):
    bad = [f"{z} {n[:12]} {p}->{q}" for z in years for n in names for p, q in [(v(a, n, z), v(b, n, z))] if not np.allclose(p, q, atol=.02)]
    return "same" if not bad else bad[:5]


def test_j_category_d():
    out = []; people = MIX[:3] + ((85, 60.25, .1, 43.05), (85, 0, 0, 0)); n = len(people)
    for ex in EX:
        for first in (ADDON, OV[0]):
            def f():
                s = sim(people, ca=None); s.set_input("carers_allowance_pre_overlap", 2026, [4500] * n)
                s.set_input("state_pension_use_assessed_category_d", 2026, [False, False, False, True, True]); s.set_input("category_d_state_pension_assessed_conditions_met", 2026, [False, False, False, True, True])
                s.calculate(first, 2026); x = ex(s); x.attrs[DATA_YEAR_KEY] = 2024; m = Microsimulation(dataset=x)
                return diff(s, m, (2024, 2026, 2027), (*SHOW, "category_d_state_pension", "state_pension_uses_split")), v(m, OV[0], 2026), v(m, "state_pension", 2026), v(m, "carers_allowance", 2026), v(m, "state_pension_uses_split", 2026)
            run(out, f"{ex.__name__} {first[:10]}", f)
    pytest.fail("\n".join(out), pytrace=False)
