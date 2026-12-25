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
        for i, k in enumerate(pe): pe[k].update(person_id={y: i + 1}, person_benunit_id={y: 1 if k != "d" else 2}, person_household_id={y: 1})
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


import traceback
from policyengine_uk.utils import entered_fractions as ef
def where_(f):
    try: f(); return "ok"
    except Exception as e:
        fr = [x for x in traceback.extract_tb(e.__traceback__)][-7:]
        return f"{type(e).__name__} {str(e)[:70]} @ " + " < ".join(f"{x.filename.split('/')[-1]}:{x.lineno}:{x.name}" for x in reversed(fr))
def marks(s): m = s.__dict__.get("_entered_fractions") or {}; return f"{len(m)} marks sizes {sorted({len(v) for v in m.values()})}"
def test_i1():
    T = []
    for dk, rk, seed, y, ry in (("single","multi",8,2017,2024),("monthly","multi",8,2017,2024),("single","single",31,2024,2025),("single","micro",9,2024,2024)):
        d = make(dk, seed, y); res(d, [y]); r = make(rk, seed + 10, ry); r.build_from_populations(d.populations); q = make("single", seed + 20, 2025)
        T.append(f"I {dk}->{rk} {y}: people {d.populations['person'].count} rec had {marks(r)} donor {marks(d)} third had {marks(q)} n {q.populations['person'].count}")
        for v in ("income_tax", "household_net_income"): T.append(f"I    first {v} " + where_(lambda: r.calculate(v, y)))
        q.build_from_populations(r.populations)
        for v in ("person_id", "adjusted_net_income", "income_tax", "household_net_income"): T.append(f"I    third {v} " + where_(lambda: q.calculate(v, y)))
    pytest.fail("\n".join(T), pytrace=False)
def couple(pay):
    n = len(pay)
    return UKSingleYearDataset(person=pd.DataFrame(dict(person_id=np.arange(1, 2*n+1), person_benunit_id=np.repeat(np.arange(1, n+1), 2), person_household_id=np.repeat(np.arange(1, n+1), 2), age=40, gender="MALE",
        employment_income=np.array([x for p in pay for x in (p, 0.)], dtype="float64"))), benunit=pd.DataFrame(dict(benunit_id=np.arange(1, n+1), is_married=True)),
        household=pd.DataFrame(dict(household_id=np.arange(1, n+1), household_weight=1., region="LONDON", tenure_type="OWNED_OUTRIGHT", rent=0., council_tax=0.)), fiscal_year=2025)
def test_i2():
    T = []
    A1, B1 = [50_270.001, 50_270., 30_000.], [50_270., 50_270.001, 30_000.]
    f = lambda s: np.asarray(s.calculate("income_tax", 2025), float)[::2].round(2).tolist()
    a_, b_ = Simulation(dataset=couple(A1)), Simulation(dataset=couple(B1)); T.append(f"J alone: A {f(a_)} {marks(a_)} | B {f(b_)}")
    d, r = Simulation(dataset=couple(A1)), Simulation(dataset=couple(B1)); r.build_from_populations(d.populations); T.append(f"J B takes A: {f(r)} (should be A) {marks(r)}")
    r = make("single", 3, 2025); r.build_from_populations(Simulation(dataset=couple(A1)).populations); T.append(f"J other takes A: {f(r)}")
    r = Simulation(dataset=couple(B1)); r.build_from_populations(Simulation(dataset=couple([50_270.]*3)).populations); T.append(f"J B takes three at the limit: {f(r)} alone {f(Simulation(dataset=couple([50_270.]*3)))}")
    pytest.fail("\n".join(T), pytrace=False)
