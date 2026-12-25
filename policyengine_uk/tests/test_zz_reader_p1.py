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

def two(pay): return dict(people={"a": dict(age={2026: 40}, employment_income={2026: pay}, savings_interest_income={2026: 9_000}, dividend_income={2026: 1_570}, uses_property_allowance={2026: False}), "b": dict(age={2026: 40})}, benunits={"f": dict(members=["a","b"], is_married={2026: True})}, households={"h": dict(members=["a","b"], region={2026: "LONDON"})})
def tx(s, y=2026): return np.asarray(s.calculate("income_tax", y), float).round(2).tolist()
def test_k1():
    T = []; P = (40_200., 40_200.001)
    for p in P: T.append(f"K alone {p}: {tx(Simulation(situation=two(p)))}")
    for g in P:
        for o in P:
            r = Simulation(situation=two(o)); r.build_from_populations(Simulation(situation=two(g)).populations); T.append(f"K donor {g} recipient {o}: {tr(lambda: tx(r))} {marks(r)}; frame reload {tr(lambda: tx(Simulation(situation=two(g)).clone()))}")
    pytest.fail("\n".join(T), pytrace=False)
def test_k2():
    T = []
    for nd, nr in ((5, 5), (8, 4), (12, 3), (40, 5), (400, 5), (3, 12)):
        for y in (2024, 2025):
            bad = 0; k = 6 if nd < 100 else 2
            for seed in range(k):
                d = Simulation(dataset=ds(seed, y, n=nd)); a = np.asarray(d.calculate("income_tax", y), float); r = Simulation(dataset=ds(seed + 40, 2025, n=nr)); r.build_from_populations(d.populations)
                try: bad += 0 if np.abs(np.asarray(r.calculate("income_tax", y), float) - a).max() < .011 else 100
                except IndexError: bad += 1
            T.append(f"K donor homes {nd} recipient homes {nr} {y}: IndexError in {bad % 100} of {k}, wrong {bad // 100}")
    pytest.fail("\n".join(T), pytrace=False)
