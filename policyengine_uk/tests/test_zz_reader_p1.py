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

@pytest.mark.parametrize("kind", ["single","f32obr","multi","frame","situation","micro","reload","monthly"])
def test_a(kind):
    T = []; T0 = time.time()
    for seed, year, ref in [(1,2015,None),(2,2019,None),(3,2023,REF),(4,2025,None),(5,2026,REF)]:
        ys = [year, 2027]
        if time.time() - T0 > 420: T.append(f'cut {kind} {seed}'); continue
        def one():
            s = make(kind, seed, year, ref); o = [dig(res(s, ys))]
            c = s.clone(); o.append("clone " + diff(res(s, ys), res(c, ys)))
            o.append("branch " + diff(res(s, ys), res(s.get_branch("q"), ys)))
            o.append("exp " + dig(res(Simulation(dataset=UKSingleYearDataset.from_simulation(s, year)), ys))[:10])
            o.append("frm " + tr(lambda: dig(res(Simulation(dataset=s.to_input_dataframe()), ys))[:10]))
            if kind != "situation": o.append("sub " + tr(lambda: dig(res(make(kind, seed, year, ref).subsample(n=3, seed=1, time_period=year), ys))[:10]))
            s.calculate("household_net_income", year); s.build_from_situation(situ(seed, year, False)); o.append("rebuilt " + dig(res(s, ys)))
            return " | ".join(o)
        T.append(f"A {kind} {seed} {year} {'ref' if ref else ''} {tr(one)}")
    pytest.fail("\n".join(T), pytrace=False)

@pytest.mark.parametrize("dk", ["single","f32obr","multi","frame","situation","micro","monthly"])
def test_b(dk):
    T = []; T0 = time.time()
    for rk, seed, year, ryear in [("single",6,2023,2025),("situation",7,2025,2023),("multi",8,2017,2024),("micro",9,2024,2024)]:
        ys = [year, year + 1]
        if time.time() - T0 > 420: T.append(f'cut {dk} {seed}'); continue
        def one():
            d = make(dk, seed, year); d0 = res(d, ys); r = make(rk, seed + 10, ryear); res(r, ys)
            if rk == "situation": r.set_input("age", 2025, np.array([30, 30, 3, 80]))
            r.build_from_populations(d.populations); o = ["vs donor " + diff(d0, res(r, ys))]
            o.append("donor moved " + diff(d0, res(d, ys)))
            for y in (year, year + 1):
                o.append(f"exp{y-year} " + tr(lambda: diff(res(Simulation(dataset=UKSingleYearDataset.from_simulation(d, y)), ys), res(Simulation(dataset=UKSingleYearDataset.from_simulation(r, y)), ys))))
            o.append("frm " + tr(lambda: diff(res(Simulation(dataset=d.to_input_dataframe()), ys), res(Simulation(dataset=r.to_input_dataframe()), ys))))
            o.append("clone " + diff(d0, res(r.clone(), ys))); o.append("branch " + diff(d0, res(r.get_branch("q"), ys)))
            r3 = make("single", seed + 20, 2025); r3.build_from_populations(r.populations); o.append("chain " + diff(d0, res(r3, ys)))
            o.append("mtr " + tr(lambda: str(float(np.abs(np.asarray(r.calculate("marginal_tax_rate", year), float) - np.asarray(d.calculate("marginal_tax_rate", year), float)).max()))))
            return " | ".join(o)
        T.append(f"B {dk}->{rk} {year}/{ryear} {tr(one)}")
    pytest.fail("\n".join(T), pytrace=False)

Y = 2024; YS = [2024, 2025]
def ex(s, y=Y): return UKSingleYearDataset.from_simulation(s, y)
def rl(s, y=Y): return res(Simulation(dataset=ex(s, y)), YS)
def fr(s): return res(Simulation(dataset=s.to_input_dataframe()), YS)
def pair(k="single", rk="single", dref=None, rref=None):
    d = make(k, 31, Y, dref); r = make(rk, 32, 2025, rref); res(r, [2025]); r.build_from_populations(d.populations); return d, r

def c1():
    d, r = pair(); n = d.populations["person"].count; o = []
    for s in (d, r):
        s.delete_arrays("employment_income_before_lsr"); s.set_input("employment_income_before_lsr", Y, np.full(n, 33_000.)); 
    return f"delete+set: live {diff(res(d,YS),res(r,YS))} exp {diff(rl(d),rl(r))} frm {diff(fr(d),fr(r))}"
def c2():
    o = []
    for v in ("savings_interest_income","age","rent","council_tax","state_pension_reported","region","person_id"):
        d, r = pair(); d.delete_arrays(v); r.delete_arrays(v)
        o.append(f"{v}: {tr(lambda: diff(res(d,YS),res(r,YS)))}/{tr(lambda: diff(rl(d),rl(r)))}/{v in ex(r).person or v in ex(r).household}")
    return "delete only " + "; ".join(o)
def c3():
    d, r = pair(); r.build_from_situation(situ(3, Y)); f = Simulation(situation=situ(3, Y))
    return f"rebuilt after adoption: live {diff(res(f,YS),res(r,YS))} exp {tr(lambda: diff(rl(f),rl(r)))} frm {tr(lambda: diff(fr(f),fr(r)))}"
def c4():
    d = make("single", 31, Y); b = d.get_branch("w"); a = res(d, YS); o = []
    b.build_from_populations(d.populations); o.append("branch<-parent " + diff(a, res(b, YS)))
    d2 = make("single", 31, Y); b2 = d2.get_branch("w"); d2.build_from_populations(b2.populations); o.append("parent<-branch " + diff(a, res(d2, YS)) + " " + tr(lambda: diff(a, rl(d2)) ))
    b3 = make("single", 31, Y).get_branch("w"); n = b3.populations["person"].count; b3.set_input("employment_income_before_lsr", Y, np.full(n, 5_000.))
    r = make("single", 32, 2025); o.append("own-input branch " + tr(lambda: str(r.build_from_populations(b3.populations))))
    return " | ".join(o)
def c5():
    d = make("single", 31, Y, REF); a = res(make("single", 31, Y), YS); o = []
    for nm, q in (("clone", d.clone()), ("baseline", d.baseline)):
        r = make("single", 32, 2025); r.build_from_populations(q.populations); o.append(f"{nm} {diff(a, res(r, YS))} exp {diff(rl(q) if nm=='baseline' else rl(d.baseline), rl(r))}")
    r = make("single", 32, 2025); ps = make("single", 31, Y).populations; import gc; gc.collect(); r.build_from_populations(ps); o.append("donor out of scope " + diff(a, res(r, YS)))
    return " | ".join(o)
def c6():
    s = make("single", 31, Y); a = res(s, YS); e = dig(rl(s)); k = len(s._user_input_keys); q = s.get_branch("q"); s.build_from_populations(s.populations)
    return f"own current populations: {diff(a, res(s, YS))} keys {k}->{len(s._user_input_keys)} exp same {e == dig(rl(s))} branch kept {'q' in s.branches}"
def c7():
    o = []
    for nm, rr in (("reported", {"gov.contrib.policyengine.disable_simulated_benefits": {"2024": True, "2025": True}}), ("rate", REF)):
        f = make("single", 31, Y, rr); d, r = pair(rref=rr); o.append(f"{nm}: vs built with it {diff(res(f, YS), res(r, YS))}")
    d, r = pair(); r.apply_reform(REF); d.apply_reform(REF); o.append("late rate " + diff(res(d, YS), res(r, YS)))
    return "recipient reform " + "; ".join(o)
def c10():
    d, r = pair(); r.baseline = r.clone(); a = d.subsample(n=3, seed=2, time_period=Y); 
    def f():
        b = r.subsample(n=3, seed=2, time_period=Y); return diff(res(a, YS), res(b, YS)) + " exp " + diff(rl(a), rl(b))
    o = "subsample after: " + tr(f); r2 = make("single", 33, 2025); r2.build_from_populations(a.populations)
    return o + " | donor subsampled: " + diff(res(a, YS), res(r2, YS)) + " exp " + diff(rl(a), rl(r2))
def c12():
    d, r = pair(); n = d.populations["person"].count
    for s in (d, r): s.set_input("weekly_hours", Y, np.full(n, 11.)); s.set_input("dividend_income", Y, np.full(n, 9_000.)); s.set_input("employment_income", 2025, np.full(n, 70_000.))
    return f"later inputs: live {diff(res(d,YS),res(r,YS))} exp {diff(rl(d),rl(r))} exp25 {diff(rl(d,2025),rl(r,2025))} frm {diff(fr(d),fr(r))}"
def c14():
    o = []
    for k in ("single","multi","situation","frame","f32obr","monthly"):
        d, r = pair(k); b = list(r.input_variables); keys = {q[0] for q in r._user_input_keys}
        for v in b: r.delete_arrays(v, "2050")
        o.append(f"{k}: donor {len(d.input_variables)} rec {len(b)} missing {sorted(set(d.input_variables)-set(b))} nokey {[v for v in b if v not in keys]} dropped by empty delete {[v for v in b if v not in r.input_variables]}")
    return "\n   ".join(o)
def c21():
    d = make("single", 31, Y); n = d.populations["person"].count; set_model_value(d, "adjusted_net_income", Y, np.full(n, 50_000.)); r = make("single", 32, 2025); r.build_from_populations(d.populations)
    return f"model value: live {diff(res(d,YS),res(r,YS))} exp {diff(rl(d),rl(r))} frm {diff(fr(d),fr(r))} in exports {'adjusted_net_income' in ex(d).person} {'adjusted_net_income' in ex(r).person}"
def c23():
    import time, resource
    x = ds(5, Y, n=3000); t = time.time(); s = Simulation(dataset=x); t1 = time.time() - t; t = time.time(); s.calculate("household_net_income", Y); t2 = time.time() - t
    r = make("single", 32, 2025); m0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss; t = time.time(); r.build_from_populations(s.populations); t3 = time.time() - t
    t = time.time(); r.calculate("household_net_income", Y); t4 = time.time() - t
    return f"time build {t1:.1f} calc {t2:.1f} adopt {t3:.2f} calc {t4:.1f} rss+{(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - m0) / 1024:.0f}MB people {s.populations['person'].count}"
def c24():
    o = []
    for v in ("state_pension_reported", "savings_interest_income"):
        d, r = pair(); p = r.populations["person"]; a = res(d, YS); donor_col = d.dataset[Y].person; donor_col.loc[:, v] = 1.0; r.dataset[Y].household.loc[:, "rent"] = 5.0
        o.append(f"{v} edit: live {diff(a, res(r, YS))} donor {diff(a, res(d, YS))}")
    d, r = pair(); q = {**d.populations, "household": r.populations["household"]}; o.append("mixed " + tr(lambda: str(r.build_from_populations(q))))
    old = r.populations; r.build_from_situation(situ(1, Y)); o.append("restore own old " + tr(lambda: str(r.build_from_populations(old))))
    return " | ".join(o)

@pytest.mark.parametrize("c", [c1,c2,c3,c4,c5,c6,c7,c10,c12,c14,c21,c23,c24])
def test_c(c): pytest.fail(f"C {c.__name__} {tr(c)}", pytrace=False)
