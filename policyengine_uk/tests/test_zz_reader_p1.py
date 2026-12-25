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
def skip_a(kind):
    T = []; T0 = time.time()
    for seed, year, ref in [(1,2015,None),(2,2019,REF),(3,2023,None),(4,2025,REF),(5,2026,None)]:
        ys = [year, 2027]
        T.append(f"A {kind} {seed} {year} {tr(lambda: dig(res(make(kind, seed, year, ref), ys)))}")
    pytest.fail("\n".join(T), pytrace=False)

from policyengine_core.reforms import Reform, set_parameter
from policyengine_uk.utils.scenario import Scenario
from policyengine_uk.reforms.cps.marriage_tax_reforms import expanded_ma_reform, marriage_neutral_it_reform
CH = "gov.contrib.conservatives.cb_hitc_household"; CPS = "gov.contrib.cps.marriage_tax_reforms."
EX = CPS + "expanded_ma.remove_income_condition"; RATE = CPS + "expanded_ma.ma_rate"; NEU = CPS + "marriage_neutral_it.neutralise_income_tax"
BO = "gov.contrib.scotland.scottish_child_payment.in_effect"; REP = "gov.contrib.policyengine.disable_simulated_benefits"; BUD = "gov.dhsc.spending"
def a(s, v, y): return np.asarray(s.calculate(v, y), float)
def fams(seed=3, year=2025, n=15):
    d = ds(seed, year, n=n); r = np.random.default_rng(seed)
    p = d.person; kid = p.employment_income.eq(0) & p.age.lt(16)
    ad = p.age.between(18, 64); p.loc[ad, "employment_income"] = r.choice([0, 20_000, 30_000, 30_001, 35_100, 40_000, 45_000, 59_999, 60_000, 60_200, 80_000, 90_000], ad.sum())
    p.loc[kid, "age"] = r.integers(0, 3, kid.sum()); return d
def ref_charge(s, y, household):
    pop = s.populations["benunit"]; ani = a(s, "adjusted_net_income", y); m = pop.members_entity_id; inc = np.bincount(m, ani, pop.count)[m] if household else ani
    pct = np.clip(np.floor((inc - 60_000) / 200 + 1e-6), 0, 100); cb = np.floor(a(s, "child_benefit", y))[m]
    return np.floor(pct * cb / 100 + 1e-6) * a(s, "is_higher_earner", y)
def far(x, y): d = np.abs(x - y); return f"{(d > 1.01).sum()}/{len(d)} differ sum {x.sum():.0f} vs {y.sum():.0f}"
def married(y=2026, i1=70_000, i2=0, region="WALES"):
    pe = {"a": dict(age={y: 40}, employment_income={y: i1}), "b": dict(age={y: 40}, employment_income={y: i2}), "c": dict(age={y: 0})}
    return dict(people=pe, benunits={"f": dict(members=list(pe), is_married={y: True})}, households={"h": dict(members=list(pe), region={y: region})})
def d1():
    o = []
    for route in ("late", "day", "range", "early25"):
        s = Simulation(dataset=fams(), reform={"day": {CH: {"2026-01-01": True}}, "range": {CH: {"2026-01-01.2027-12-31": True}}, "early25": {CH: {"2025-01-01.2035-12-31": True}}}.get(route))
        if route == "late": res(s, [2026]); s.apply_reform({CH: {"2026-01-01": True}})
        o.append(route + " " + " ".join(f"{y}: hh {far(a(s, 'CB_HITC', y), ref_charge(s, y, True))} indiv {far(a(s, 'CB_HITC', y), ref_charge(s, y, False))};" for y in (2025, 2026, 2028)))
    return "\n   ".join(o)
def d2():
    o = []
    for nm, first, then in (("on25 all, off from 2027", {CH: {"2025-01-01.2035-12-31": True}}, {CH: {"2027-01-01.2035-12-31": False}}), ("on25 all, off all", {CH: {"2025-01-01.2035-12-31": True}}, {CH: {"2025-01-01.2035-12-31": False}}), ("on25 only, then late on 2027", {CH: {"2025": True}}, {CH: {"2027-01-01.2027-12-31": True}})):
        s = Simulation(dataset=fams(), reform=first); res(s, [2026]); s.apply_reform(then)
        o.append(nm + ": " + "; ".join(f"{y} switch {bool(s.tax_benefit_system.parameters(y).gov.contrib.conservatives.cb_hitc_household)} got {a(s,'CB_HITC',y).sum():.0f} hh {ref_charge(s,y,True).sum():.0f} indiv {ref_charge(s,y,False).sum():.0f}" for y in (2025, 2026, 2027)))
    return "\n   ".join(o)
def d3():
    o = []
    for late in (False, True):
        k = {BO: {"2027-01-01.2035-12-31": True}}; b = Simulation(dataset=fams()); s = Simulation(dataset=fams(), reform=None if late else k)
        for z in (b, s): n = z.populations["benunit"].count; [z.set_input("universal_credit", y, np.full(n, 4_000.)) for y in (2023, 2025, 2026, 2027, 2028)]
        if late: a(s, "scottish_child_payment", 2027); s.apply_reform(k)
        o.append(f"late {late} " + "; ".join(f"{y} {a(b,'scottish_child_payment',y).sum():.0f}->{a(s,'scottish_child_payment',y).sum():.0f}, babies {sorted(set(np.round(a(s,'scottish_child_payment',y)[a(s,'age',y) < 1], 1).tolist()))}" for y in (2025, 2026, 2027, 2028)))
    return "\n   ".join(o)
def one(f, y=2026):
    try: s = f()
    except Exception as e: return f"{type(e).__name__}: {str(e)[:70]}.."
    return f"tax {a(s,'income_tax',y).sum():.0f} net {a(s,'household_net_income',y).sum():.0f}"
KEYS = ["2025", "2025-01-01.2100-12-31", "2026", "2026-01-01.2100-12-31", "2025-04-06.2100-12-31", "2026-04-06"]
def d4():
    o = []
    for nm, p, v in (("EX", EX, True), ("RATE", RATE, .5), ("NEU", NEU, True), ("REP", REP, True), ("BUD", BUD, 400.), ("CH", CH, True)):
        for k in KEYS: o.append(f"{nm} {k}: " + one(lambda: Simulation(situation=married(), reform={p: {k: v}})))
        o.append(f"{nm} scalar: " + one(lambda: Simulation(situation=married(), reform={p: v})) + " | from_dict " + one(lambda: Simulation(situation=married(), reform=Reform.from_dict({p: {"2025-01-01.2100-12-31": v}}, "policyengine_uk"))) + " | scenario pc " + one(lambda: Simulation(situation=married(), scenario=Scenario(parameter_changes={p: v}))))
    return "\n   ".join(o)
def late(*rs, **k):
    s = Simulation(situation=married(**k)); a(s, "income_tax", 2026)
    for r in rs: s.apply_reform(r)
    return s
def d5():
    o = []
    for nm, p, cl in (("EX", EX, expanded_ma_reform), ("NEU", NEU, marriage_neutral_it_reform)):
        on = {p: {"2025-01-01.2035-12-31": True}}
        o.append(f"{nm} built {one(lambda: Simulation(situation=married(), reform=on))} | late (switch, class) {one(lambda: late((on, cl)))} | late class then switch {one(lambda: late(cl, on))} | late class only {one(lambda: late(cl))} | built (class, day switch) {one(lambda: Simulation(situation=married(), reform=(cl, {p: {'2026-01-01': True}})))} | base {one(lambda: Simulation(situation=married()))}")
    def twice():
        s = Simulation(situation=married()); on = {NEU: {"2025-01-01.2035-12-31": True}}
        try: s.apply_reform(on)
        except ValueError: pass
        s.apply_reform(on); return s
    o.append("second try after error: " + one(twice))
    return "\n   ".join(o)
def d6():
    o = []
    g = "gov.economic_assumptions.yoy_growth.obr.consumer_price_index"
    for nm, r in (("cpi yr", {g: {"2026": .05}}), ("cpi day", {g: {"2026-01-01": .05}}), ("pa", {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2026-01-01": 15_000}}), ("budget same", {BUD: {"2025": 215.6}}), ("off", {CH: {"2026-01-01": False}, NEU: {"2026-01-01": False}, RATE: {"2026-01-01": .1}})):
        o.append(f"{nm}: built {one(lambda: Simulation(situation=married(), reform=r))} | late {one(lambda: late(r))} | scenario.apply {one(lambda: (lambda s: (Scenario.from_reform(r).apply(s), s)[1])(Simulation(situation=married())))}")
    s = Simulation(situation=married(i1=45_000, i2=45_000)); b = s.get_branch("iso", clone_system=True); c = s.clone(); b.apply_reform({CH: {"2026-01-01": True}})
    o.append(f"isolated branch {a(b,'CB_HITC',2026).sum():.0f} parent {a(s,'CB_HITC',2026).sum():.0f} clone {a(c,'CB_HITC',2026).sum():.0f}")
    c.apply_reform({CH: {"2026-01-01": True}}); o.append(f"clone late {a(c,'CB_HITC',2026).sum():.0f} its parent new calc {a(s,'CB_HITC',2027).sum():.0f} parent baseline {a(s.baseline,'CB_HITC',2026).sum():.0f} mtr {a(c,'marginal_tax_rate',2026).round(3).tolist()}")
    s = Simulation(situation=married(i1=45_000, i2=45_000), reform=set_parameter(CH, True, period="year:2026:3")); o.append(f"set_parameter {a(s,'CB_HITC',2026).sum():.0f} meta {type(s.tax_benefit_system.variables['CB_HITC']).__name__} unit {s.tax_benefit_system.variables['CB_HITC'].unit} deps ok")
    return "\n   ".join(o)

def f1():
    o = []
    for i1, i2 in ((70_000, 0), (45_000, 45_000), (30_000, 5_000)):
        on = {NEU: {"2025-01-01.2035-12-31": True}}; k = dict(i1=i1, i2=i2)
        o.append(f"{i1}/{i2}: law {one(lambda: late(**k))} | built {one(lambda: Simulation(situation=married(**k), reform=on))} | late (switch, class) {one(lambda: late((on, marriage_neutral_it_reform), **k))} | built (class, day) {one(lambda: Simulation(situation=married(**k), reform=(marriage_neutral_it_reform, {NEU: {'2026-01-01': True}})))}")
    return "\n   ".join(o)
def f2():
    o = []; k = dict(i1=45_000, i2=45_000)
    for nm, first, then in (("on 2025+, off 2027+", {CH: {"2025-01-01.2035-12-31": True}}, {CH: {"2027-01-01.2035-12-31": False}}), ("on 2025+, off 2027+ as Scenario", {CH: {"2025-01-01.2035-12-31": True}}, "S"), ("NEU on 2025+, off 2027+", {NEU: {"2025-01-01.2035-12-31": True}}, {NEU: {"2027-01-01.2035-12-31": False}}), ("built in one go", {CH: {"2025-01-01.2026-12-31": True}}, None)):
        s = Simulation(situation=married(**k), reform=first); a(s, "CB_HITC", 2027); r = "ok"
        try:
            if then == "S": Scenario.from_reform({CH: {"2027-01-01.2035-12-31": False}}).apply(s)
            elif then: s.apply_reform(then)
        except ValueError as e: r = str(e)[:60]
        p = s.tax_benefit_system.parameters(2027).gov.contrib
        o.append(f"{nm}: {r} switch 2027 {p.conservatives.cb_hitc_household} {p.cps.marriage_tax_reforms.marriage_neutral_it.neutralise_income_tax} charge 26/27 {a(s,'CB_HITC',2026).sum():.0f} {a(s,'CB_HITC',2027).sum():.0f} tax 27 {a(s,'income_tax',2027).sum():.0f} law {a(s.baseline,'CB_HITC',2027).sum():.0f} {a(s.baseline,'income_tax',2027).sum():.0f}")
    return "\n   ".join(o)
def f3():
    s = Simulation(situation=married()); P = lambda: [round(float(s.tax_benefit_system.parameters.get_child(BUD)(y)), 2) for y in range(2023, 2030)]
    o = [str(P())]
    try: s.apply_reform({BUD: {"2025": 215.6}})
    except ValueError as e: o.append(str(e))
    o.append(str(P())); return " ".join(o)
@pytest.mark.parametrize("c", [f1, f2, f3])
def test_f(c): pytest.fail(f"F {c.__name__} {tr(c)}", pytrace=False)
