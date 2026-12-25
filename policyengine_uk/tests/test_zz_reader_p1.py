"""Throwaway table, not for merging."""
import hashlib, time, warnings
import numpy as np, pandas as pd, pytest
from policyengine_uk import Simulation, Microsimulation
from policyengine_uk.data import UKSingleYearDataset, UKMultiYearDataset
from policyengine_uk.data.savings_income_projection import GDP_PER_HEAD, OBR_SAVINGS_INCOME_2022_2025
from policyengine_uk.utils.supplied_inputs import set_model_value
warnings.simplefilter("ignore")
V = ["household_net_income","income_tax","national_insurance","universal_credit","child_benefit","state_pension",
     "capital_gains_tax","pension_credit","savings_interest_income","self_employment_income","council_tax","household_weight"]
REG = ["LONDON","WALES","SCOTLAND","NORTHERN_IRELAND","NORTH_EAST"]
INC = [0,1,6_500,12_570,16_000,30_000,50_270,60_000,80_000,100_000,125_140,250_000]
REF = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2015-01-01.2035-12-31": 0.25}}

def ds(seed, year, n=5, rule=GDP_PER_HEAD, f32=False, big=False):
    r = np.random.default_rng(seed); P, B, H = [], [], []
    off = 900_000_000 if big else 0
    for h in range(n):
        hid = off + h + 1 + 10 * seed
        H.append(dict(household_id=hid, household_weight=float(r.integers(1, 900)), region=REG[(h + seed) % 5],
                      tenure_type=str(r.choice(["OWNED_OUTRIGHT","RENT_PRIVATELY"])), rent=float(r.choice([0, 6_000, 14_400])),
                      council_tax=float(r.choice([0, 1_300, 2_400]))))
        units = [["one"],["couple"],["couple","kid","kid"],["one","kid"],["old","old"]][(h + seed) % 5]
        units = [units] + ([["one"]] if r.random() < .4 else [])
        for u in units:
            bid = off + len(B) + 1 + 100 * seed; B.append(dict(benunit_id=bid)); mem = []
            for k in u: mem += [k, k] if k == "couple" else [k]
            for k in mem:
                age = {"kid": int(r.integers(0, 16)), "old": int(r.integers(66, 90))}.get(k, int(r.integers(18, 65)))
                ad = k != "kid"
                P.append(dict(person_id=off + len(P) + 1 + 1000 * seed, person_benunit_id=bid, person_household_id=hid, age=age,
                    gender=str(r.choice(["MALE","FEMALE"])), employment_income=float(r.choice(INC)) if ad and k != "old" else 0.0,
                    self_employment_income=float(r.choice([0, 0, -5_000, 1_000, 9_000])) if ad else 0.0,
                    savings_interest_income=float(r.choice([0, 500, 1_000, 7_000])) if ad else 0.0,
                    capital_gains_badr=float(r.choice([0, 0, 3_000, 40_000])) if ad else 0.0,
                    state_pension_reported=float(r.choice([0, 5_967, 11_000])) if k == "old" else 0.0,
                    hours_worked=float(r.choice([0, 800, 1_900])) if ad else 0.0))
    p = pd.DataFrame(P)
    if f32: p = p.astype({c: "float32" for c in p if p[c].dtype == "float64"})
    return UKSingleYearDataset(person=p, benunit=pd.DataFrame(B), household=pd.DataFrame(H), fiscal_year=year, savings_income_projection=rule)

def situ(seed, year, ids=True):
    r = np.random.default_rng(seed + 50); y = year
    pe = {"a": dict(age={y: 44}, employment_income={y: float(r.choice(INC))}, savings_interest_income={y: 900}),
          "b": dict(age={y: 41}, employment_income={y: float(r.choice(INC))}, self_employment_income={y: -2_000}),
          "c": dict(age={y: 6}), "d": dict(age={y: 71}, state_pension_reported={y: 6_000})}
    bu = {"u1": dict(members=["a","b","c"]), "u2": dict(members=["d"])}
    ho = {"h": dict(members=list(pe), region={y: REG[seed % 5]}, council_tax={y: 1_500}, rent={y: 7_000})}
    if ids:
        for i, k in enumerate(pe): pe[k]["person_id"] = {y: i + 1}
        bu["u1"]["benunit_id"] = {y: 1}; bu["u2"]["benunit_id"] = {y: 2}; ho["h"]["household_id"] = {y: 1}
    return dict(people=pe, benunits=bu, households=ho)

def make(kind, seed, year, reform=None, cls=Simulation):
    if kind == "single": return cls(dataset=ds(seed, year), reform=reform)
    if kind == "f32obr": return cls(dataset=ds(seed, year, rule=OBR_SAVINGS_INCOME_2022_2025, f32=True, big=True), reform=reform)
    if kind == "multi":
        return cls(dataset=UKMultiYearDataset(datasets=[ds(seed, year), ds(seed, year + 1)]), reform=reform)
    if kind == "frame": return cls(dataset=Simulation(dataset=ds(seed, year)).to_input_dataframe(), reform=reform)
    if kind == "situation": return cls(situation=situ(seed, year), reform=reform)
    if kind == "micro": return make("single", seed, year, reform, Microsimulation)
    if kind == "reload": return cls(dataset=UKSingleYearDataset.from_simulation(Simulation(dataset=ds(seed, year)), year), reform=reform)
    if kind == "monthly":
        s = make("single", seed, year, reform); n = s.populations["person"].count
        s.set_input("hours_worked", year, np.full(n, 700.)); s.set_input("employment_income", year + 1, np.full(n, 20_000.)); return s
    raise KeyError(kind)

def res(s, years):
    out = {}
    for v in V:
        for y in years:
            try: out[v, y] = np.asarray(s.calculate(v, y), dtype=float)
            except Exception as e: out[v, y] = f"{type(e).__name__}:{str(e)[:60]}"
    return out

def dig(o):
    h = hashlib.md5()
    for k, a in sorted(o.items()): h.update(str(k).encode()); h.update(a.encode() if isinstance(a, str) else np.round(a, 2).tobytes())
    t = sum(a.sum() for k, a in o.items() if k[0] == "household_net_income" and not isinstance(a, str))
    bad = sorted({a for a in o.values() if isinstance(a, str)})
    return f"{h.hexdigest()[:10]} {t:.2f}" + (f" ERR {bad[:2]}" if bad else "")

def diff(a, b):
    w = []
    for k in a:
        x, y = a[k], b[k]
        if isinstance(x, str) or isinstance(y, str):
            if str(x) != str(y): w.append((9e9, k, str(x)[:40], str(y)[:40]))
        elif x.shape != y.shape: w.append((8e9, k, x.shape, y.shape))
        else:
            d = float(np.abs(x - y).max()) if x.size else 0.0
            if d > .011: w.append((d, k))
    if not w: return "0"
    m = max(w, key=lambda t: t[0]); return f"{len(w)}cells max {m[0]:.0f} {m[1][0]}@{m[1][1]}" + (f" {m[2:]}" if len(m) > 2 else "")

def tr(f):
    try: return f()
    except Exception as e: return f"{type(e).__name__}: {str(e)[:90]}"


@pytest.mark.parametrize("kind", ["single","f32obr","multi","frame","situation","micro"])
def test_a(kind):
    T = []; T0 = time.time()
    for seed, year, ref in [(1,2015,None),(2,2019,REF),(3,2023,None),(4,2025,REF),(5,2026,None)]:
        ys = [year, 2027]
        T.append(f"A {kind} {seed} {year} {tr(lambda: dig(res(make(kind, seed, year, ref), ys)))}")
    pytest.fail("\n".join(T), pytrace=False)

import copy, math, pickle
from operator import attrgetter
from policyengine_core.parameters import ParameterNodeAtInstant, ParameterNode, Parameter
from policyengine_uk.system import system
from policyengine_uk.utils.parameters import REMOVED_PARAMETERS
A = np.array([1., 2.]); BB = np.array([True, False])
OPS = {"x*52": lambda v: v * 52, "arr*x": lambda v: A * v, "arr+x": lambda v: A + v, "arr>x": lambda v: A > v, "bool&x": lambda v: BB & v, "x&1": lambda v: v & True, "~x": lambda v: ~v, "not x": lambda v: not v,
  "x[0]": lambda v: v[0], "x['a']": lambda v: v["a"], "x[arr]": lambda v: v[np.array(["a"])], "len": len, "list": list, "'a' in x": lambda v: "a" in v, "isin": lambda v: np.isin(np.array(["a"]), v), "sum": sum, "np.sum": np.sum,
  "where": lambda v: np.where(BB, v, 0), "where.sum": lambda v: np.where(BB, v, 0).sum(), "maximum": lambda v: np.maximum(A, v), "asarray float": lambda v: np.asarray(v, dtype=float), "np.array": np.array,
  "f-string": lambda v: f"{v}", "f.2f": lambda v: f"{v:.2f}", "str": str, "hash": hash, "x.amount": lambda v: v.amount, "x.calc(1)": lambda v: v.calc(A), "x()": lambda v: v(), "floor": math.floor, "is None": lambda v: v is None, "==self": lambda v: v == v, "sorted": sorted, "max(x,1)": lambda v: max(v, 1)}
def test_ops():
    T = []
    for nm, f in OPS.items():
        out = {}
        for path in REMOVED_PARAMETERS:
            if path.endswith("age.male"): continue
            v = attrgetter(path)(system.parameters("2025"))
            try: x = f(v); r = f"no error -> {str(x)[:30]!r}"
            except Exception as e: r = "DIRECTIONS" if "has been removed" in str(e) else f"{type(e).__name__}: {str(e)[:70]}"
            out[r] = out.get(r, 0) + 1
        T.append(f"O {nm}: {out}")
    pytest.fail("\n".join(T), pytrace=False)
def leaves(n, path=""):
    if isinstance(n, ParameterNodeAtInstant):
        for k in n: yield from leaves(n[k], f"{path}.{k}")
    else: yield path, n
def test_tree():
    T = []
    for d in ("2015-01-01", "2023-06-30", "2025", "2031-04-06", "1990-01-01"):
        t = system.parameters(d); L = dict(leaves(t)); h = hashlib.md5(); 
        for k, v in sorted(L.items()):
            if k[1:] not in REMOVED_PARAMETERS: h.update((k + repr(v)).encode())
        T.append(f"T {d} leaves {len(L)} hash {h.hexdigest()[:8]} repr {hashlib.md5(repr(t).encode()).hexdigest()[:8]} deep {repr(copy.deepcopy(t)) == repr(t)} dir {len(dir(t.gov.dwp))}")
    def cmpr():
        x, y = dict(leaves(system.parameters("2025"))), dict(leaves(system.parameters("2026"))); return sum(1 for k in x if k in y and not isinstance(x[k], (list, np.ndarray)) and x[k] != y[k])
    T.append("T compare two dates leaf by leaf: " + str(tr(cmpr)))
    for p in ("gov.dwp.carer_premium", "gov.dft.bus", "gov.dwp.state_pension.age", "gov.dwp.ESA.exempt_work"):
        n = attrgetter(p)(system.parameters("2025")); T.append(f"T {p}[array]: " + str(tr(lambda: type(n[np.array(['single'])]).__name__)) + " children " + ",".join(n)[:120])
    m = attrgetter("gov.dwp.state_pension.age.male")(system.parameters("2025")); T.append(f"T male {type(m).__name__} {m.age}")
    T.append("T clone " + str(tr(lambda: len(dict(leaves(system.parameters.clone()("2025")))))) + " removed node called " + str(tr(lambda: type(system.parameters.gov.dwp.carer_premium.children['couple']("2025")).__name__)))
    for p in ("gov.dwp.carer_premium.couple", "gov.dwp.state_pension.age.male"):
        T.append(f"T reform {p}: " + str(tr(lambda: type(Simulation(situation={"age": 40}, reform={p: {"2025": 5}})).__name__)) + " | late " + str(tr(lambda: Simulation(situation={"age": 40}).apply_reform({p: {"2025": 5}}))))
    T.append("T male.age reform " + str(tr(lambda: Simulation(situation={"age": 40}, reform={"gov.dwp.state_pension.age.male.age": {"2025": 70}}).tax_benefit_system.parameters("2025").gov.dwp.state_pension.age.male.age)))
    pytest.fail("\n".join(T), pytrace=False)

def test_trace():
    from policyengine_core.tracers import TracingParameterNodeAtInstant
    T = []
    def f():
        s = Simulation(situation={"age": 40, "employment_income": 30_000}, trace=True); s.calculate("income_tax", 2025)
        n = TracingParameterNodeAtInstant(s.tax_benefit_system.parameters("2025"), s.tracer); o = []
        def go():
            v = n.gov.dwp.carer_premium.couple; o.append(type(v).__name__); return v * 52
        o.append(str(tr(go))); return o
    T.append("R traced: " + str(tr(f)))
    def g():
        s = Simulation(situation={"age": 40, "employment_income": 30_000}, trace=True)
        from policyengine_core.variables import Variable
        from policyengine_core.reforms import Reform
        from policyengine_core.periods import YEAR
        from policyengine_uk.entities import Person
        class zz(Variable):
            value_type = float; entity = Person; definition_period = YEAR; label = "z"
            def formula(person, period, parameters): return person("age", period) * parameters(period).gov.dwp.carer_premium.couple
        class R(Reform):
            def apply(self): self.add_variable(zz)
        s.apply_reform(R); return s.calculate("zz", 2025)
    T.append("R in a formula: " + str(tr(g)))
    pytest.fail("\n".join(T), pytrace=False)
