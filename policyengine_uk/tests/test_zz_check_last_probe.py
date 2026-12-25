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


def test_g_first_years():
    from policyengine_uk.system import system
    out = []
    for path in ("basic_state_pension.amount", "new_state_pension.amount", "cpi"):
        def has(y):
            g = system.parameters(y).gov
            if path == "cpi": return hasattr(g.economic_assumptions.indices, "september_cpi_uprating")
            a, b = path.split("."); return hasattr(getattr(g.dwp.state_pension, a), b)
        out.append(f"{path} missing in {[y for y in range(1990, 2030) if not has(y)]}")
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
        for reform in (None, zero, high):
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


def diff(a, b, years=(2024, 2025, 2028), names=SHOW):
    bad = [f"{z} {n[:12]} {p}->{q}" for z in years for n in names for p, q in [(v(a, n, z), v(b, n, z))] if not np.allclose(p, q, atol=.02)]
    return "same" if not bad else bad[:5]


def test_h_reviewer():
    out = []
    for ex in EX:
        def named():
            r = additional(lambda p, t, q: p.simulation.get_branch("scenario").calculate("employment_income", t))
            s = Microsimulation(dataset=UKMultiYearDataset(datasets=[year_dataset([pensioner(75, 160)], 2024)]), reform=r); s.drop_computed_arrays()
            s.get_branch("scenario").set_input("employment_income", 2024, [1000]); s.calculate(BASIC, 2024)
            m = Microsimulation(dataset=ex(s), reform=r); return [v(m, n) for n in (*C, "state_pension")], [v(s, n) for n in (*C, "state_pension")]
        run(out, f"P1 {ex.__name__}", named)
        def abolish():
            s = sim(); s.calculate(ADDON, 2024); m = Microsimulation(dataset=ex(s), reform={"gov.contrib.abolish_state_pension": True}); return [v(m, n) for n in SHOW]
        run(out, f"P2 abolish {ex.__name__}", abolish)
        def boom(p, t, q): raise TypeError("fault in reform")
        def early():
            s = Simulation(dataset=UKMultiYearDataset(datasets=[year_dataset([pensioner(75, 160)], 2024)]), reform=additional(boom)); s.set_input(BASIC, 1990, [1000]); s.set_input(NEW, 1990, [0]); return sorted(c for c in ex(s) if "1990" in c)
        run(out, f"P2 1990 {ex.__name__}", early)
        def missing():
            s = sim(); s.delete_arrays("state_pension_addon_weekly_base", 2024); s.set_input(ADDON, 2024, [3913]); return v(s, NEW), v(s, "state_pension_uses_split")
        if ex is frame: run(out, "P3", missing)
        def weights():
            s = sim(); s.calculate(ADDON, 2026); h = lambda: {n: set(map(str, s.get_holder(n).get_known_periods())) for n in s.tax_benefit_system.variables}
            a = h(); ex(s); b = h(); return {n: len(b[n] - a[n]) for n in b if b[n] != a[n]}
        run(out, f"P3 stored {ex.__name__}", weights)
    pytest.fail("\n".join(out), pytrace=False)


def test_i_more():
    out = []
    MIXED = MIX + ((70, 240, .8, 240 - .8 * 221.2),)
    types = ["BASIC", "BASIC", "BASIC", "NEW", "NONE", "BASIC", "BASIC", "NEW"]
    MIXED = MIXED[:3] + ((70, 100, .2, 100 - .2 * 221.2),) + MIXED[4:]
    regions = ["SCOTLAND", "WALES", "NORTHERN_IRELAND", "SCOTLAND", "LONDON", "SCOTLAND", "SCOTLAND", "SCOTLAND"]
    make = lambda **k: sim(MIXED, types=types, regions=regions, **k)
    out.append(f"uses {v(make(), 'state_pension_uses_split')} pension {v(make(), 'state_pension')} overlap {v(make(), OV[0])}")
    for ex in EX:
        def back(s, **k):
            x = ex(s); x.attrs[DATA_YEAR_KEY] = 2024; return Microsimulation(dataset=x, **k)
        def second():
            s = make(); s.calculate(ADDON, 2024); a = back(s); a.calculate(BASIC, 2025); return diff(s, back(a)) if ex is frame else diff(s, back(a), (2024,))
        run(out, f"{ex.__name__} second export", second)
        def catd():
            s = make(); n = len(MIXED)
            s.set_input("state_pension_use_assessed_category_d", 2024, np.arange(n) % 3 == 1); s.set_input("category_d_state_pension_assessed_conditions_met", 2024, np.ones(n, bool)); s.calculate(NEW, 2024)
            return diff(s, back(s), (2024,)), v(s, OV[0]), v(s, "state_pension_uses_split")
        run(out, f"{ex.__name__} category D", catd)
        def sub():
            s = make(); k = s.subsample(n=4, seed="a") or s; k.calculate(ADDON, 2024); return len(k.persons.ids), diff(k, back(k))
        run(out, f"{ex.__name__} subsample", sub)
        def wrong(first):
            def f():
                s = make(); s.calculate("is_SP_age", 2022); [s.calculate(n, 2024) for n in first]; m = Microsimulation(dataset=ex(s)); return min(m.dataset.years), diff(s, m, (2024,))
            return f
        run(out, f"{ex.__name__} wrong year, one", wrong((ADDON,))); run(out, f"{ex.__name__} wrong year, all", wrong(C))
        def wrong_later():
            s = make(); s.calculate("is_SP_age", 2022); s.calculate(ADDON, 2027); m = Microsimulation(dataset=ex(s)); return diff(s, m, (2027,))
        run(out, f"{ex.__name__} wrong year, 2027", wrong_later)
        def hand():
            s = sim(); s.calculate(ADDON, 2024); m = back(s); v(m, "carers_allowance"); m.set_input(ADDON, 2024, [1000]); m.set_input("state_pension_uses_split", 2024, [False])
            return [v(m, n) for n in SHOW]
        run(out, f"{ex.__name__} by hand", hand)
        def none(ca, people):
            def f():
                s = sim(people, ca=ca); s.calculate(ADDON, 2024); return diff(s, back(s))
            return f
        run(out, f"{ex.__name__} no award", none(0, MIX)); run(out, f"{ex.__name__} nil report", none(4000, ((75, 0, 0, 0), (85, .25, 0, 0), (75, 169.5, 1, 0), (75, 169.5, 0, 169.5))))
        def two():
            d = [year_dataset([pensioner(75, w)], y, person_inputs={"state_pension_flat_share": .5, "state_pension_addon_weekly_base": a, "state_pension_split_type": "BASIC"}) for y, w, a in ((2024, 160, 75.25), (2025, 170, 170 - .5 * 176.45))]
            s = Microsimulation(dataset=UKMultiYearDataset(datasets=d)); s.drop_computed_arrays(); s.set_input("carers_allowance_pre_overlap", 2024, [4000]); s.calculate(BASIC, 2025); return diff(s, back(s))
        run(out, f"{ex.__name__} two data years", two)
        def supplied():
            s = make(); s.set_input(BASIC, 2024, [0, 100, 0, 0, 0, 0, 0, 0]); return diff(s, back(s), (2024,)), v(s, "state_pension_uses_split")
        run(out, f"{ex.__name__} one supplied", supplied)
    pytest.fail("\n".join(out), pytrace=False)
