"""Throwaway comparison, not for merging."""
import math, random, time, types, hashlib, collections
from pathlib import Path
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_core.periods import period as P

HERE = Path(__file__).parent
HOME, OUT, LON = "LIVING_WITH_PARENTS", "AWAY_OUTSIDE_LONDON", "AWAY_IN_LONDON"
ARR, INC = "maintenance_loan_living_arrangement", "maintenance_loan_household_income"

def load(ver, sim):
    out = []
    en = sim.tax_benefit_system.variables[ARR].possible_values
    for short, name in (("income", INC), ("arr", ARR)):
        m = types.ModuleType(f"zz_{ver}_{short}")
        exec(compile((HERE / f"zz_{ver}_{short}.txt").read_text(), m.__name__, "exec"), m.__dict__)
        m.MaintenanceLoanLivingArrangement = en
        if "Region" in m.__dict__: m.Region = sim.tax_benefit_system.variables["region"].possible_values
        if ver == "head" or ver == "old":
            # helpers imported from the arrangement file compare with the installed enum
            pass
        out.append((m, getattr(m, name).formula))
    if ver == "fix": out[0][0].in_parents_unit = out[1][0].in_parents_unit
    return [f for m, f in out]

def supplied(sim, name, per):
    from policyengine_uk.utils.supplied_inputs import supplied_input
    try:
        return supplied_input(sim.populations["person"], name, per)
    except ValueError:  # main does not register the name
        h = sim.get_holder(name)
        return h.get_array(per) if (name, "default", per) in sim._user_input_keys else None

def loan(sim, year, income, arr, special, ok):
    p = sim.tax_benefit_system.parameters(f"{year}-06-01").gov.dfe.maintenance_loans
    k = {HOME: "living_with_parents", OUT: "away_outside_london", LON: "away_in_london"}
    r = np.zeros(len(income))
    st = lambda x, lo, s: math.floor(round(max(0, round(float(x) * 100) - lo * 100) / (100 * s), 6))
    for i in range(len(income)):
        if not ok[i]: continue
        a, x = k[arr[i]], income[i]
        if special[i]:
            v = p.full_time.maximum_entitled_to_benefits[a] - st(min(x, 42875), 25000, float(p.full_time.taper.entitled_to_benefits.first_stage[a])) - st(x, 42875, float(p.full_time.taper.entitled_to_benefits.second_stage[a]))
        else:
            v = p.full_time.maximum[a] - st(x, 25000, float(p.full_time.taper.not_entitled[a]))
        r[i] = max(v, p.full_time.minimum[a])
    return r

def build(homes, year):
    """homes: list of dict(units=[{name: inputs}], tenure, region)"""
    S = dict(people={}, benunits={}, households={})
    for h, home in enumerate(homes):
        mem = []
        for u, unit in enumerate(home["units"]):
            names = []
            for n, d in unit.items():
                S["people"][f"{h}_{n}"] = {k: {year: v} for k, v in d.items() if not k.startswith("_")}
                names.append(f"{h}_{n}")
            S["benunits"][f"{h}_{u}"] = dict(members=names)
            mem += names
        S["households"][str(h)] = dict(members=mem, region={year: home.get("region", "NORTH_WEST")})
        if home.get("tenure"): S["households"][str(h)]["tenure_type"] = {year: home["tenure"]}
    return Simulation(situation=S), list(S["people"])

def versions(sim, year):
    per = P(str(year)); pop = sim.populations["person"]
    par = sim.tax_benefit_system.parameters
    ok = sim.calculate("maintenance_loan_eligible", year)
    sp = sim.calculate("maintenance_loan_entitled_to_benefits", year)
    res = {}
    onhead = "dfe.maintenance_loans.household_income.dependent_child_deduction" in str([q.name for q in par.gov.dfe.maintenance_loans.household_income.get_descendants()])
    for v in ("main", "head", "fix") if onhead else ("main",):
        fi, fa = load(v, sim)
        inc = supplied(sim, INC, per)
        if inc is None: inc = fi(pop, per, par)
        a = supplied(sim, ARR, per)
        a = fa(pop, per, par) if a is None else a
        a = [str(getattr(x, "name", x)) for x in (a.decode() if hasattr(a, "decode") else a)]
        if supplied(sim, ARR, per) is None:
            hr = sim.calculate("region", year); hr = [str(getattr(x, "name", x)) for x in hr]
            hh = sim.populations["household"].members_entity_id
            rg = [hr[j] for j in hh]
            a = [LON if x == OUT and q == "LONDON" else x for x, q in zip(a, rg)]
        inc = np.asarray(inc, dtype=float) + np.zeros(len(ok))
        res[v] = (inc, a, loan(sim, year, inc, a, sp, ok))
    model = sim.calculate("maintenance_loan", year)
    return res, model, ok, sp, onhead

def p(age, pay=None, **k):
    d = dict(age=age, **k)
    if pay is not None: d["employment_income"] = pay
    return d
S = lambda age=20, **k: dict(age=age, in_HE=True, **k)
E = {ARR: HOME}
CL = lambda d, v: dict(d, is_claimant_or_partner=v)
R = "RENT_PRIVATELY"
PP, EP = "personal_pension_contributions", "employee_pension_contributions"
NAE = "is_in_non_advanced_education"
# name, year, units, tenure, law income, law arrangement
NAMED = [
 ("H1 ent mum20+baby own unit, no flag; gran 45 45k rent", 2024, [dict(m=p(45,45000)), dict(s=S(20,**E), b=p(1))], R, 0, HOME),
 ("H2 same, owned, gran 60", 2024, [dict(m=p(60,45000)), dict(s=S(20,**E), b=p(1))], "OWNED_OUTRIGHT", 0, HOME),
 ("H3 same, owned, gran 48", 2024, [dict(m=p(48,45000)), dict(s=S(20,**E), b=p(1))], "OWNED_OUTRIGHT", 0, HOME),
 ("H1f flagged, rent", 2024, [dict(m=p(45,45000)), dict(s=S(20,is_parent=True,**E), b=p(1))], R, 0, HOME),
 ("H4 not entered, all in one family, no flags", 2024, [dict(f=p(48,30000), m=p(46,20000), s=S(20), b=p(1))], None, 0, HOME),
 ("Q1 fam 62 20k + 40 30k, both flagged, rent", 2024, [dict(f=p(62,20000,is_parent=True), m=p(40,30000,is_parent=True), s=S(19))], R, 50000, HOME),
 ("Q2 gran 70 12k + mum 45 38k flagged, rent", 2024, [dict(g=p(70,private_pension_income=12000), m=p(45,38000,is_parent=True), s=S(20))], R, 38000, HOME),
 ("Q3 ent, unit gran 70 12k + mum 45 26k flagged; own unit", 2024, [dict(g=p(70,private_pension_income=12000), m=p(45,26000,is_parent=True)), dict(s=S(20,**E))], R, 26000, HOME),
 ("Q4 ent, unit gran 70 12k + mum 45 26k no flag; own unit", 2024, [dict(g=p(70,private_pension_income=12000), m=p(45,26000)), dict(s=S(20,**E))], R, 26000, HOME),
 ("K1 fam 50k, wife no pay SIPP 3.6k", 2024, [dict(f=p(48,50000), m=p(46,0,**{PP:3600}), s=S(19))], None, 50000, HOME),
 ("K2 ent own unit dad 50k + wife SIPP 3.6k rent", 2024, [dict(f=p(48,50000), m=p(46,0,**{PP:3600})), dict(s=S(19,**E))], R, 50000, HOME),
 ("K3 ent own unit dad 24k + wife 5k SIPP 9k rent", 2024, [dict(f=p(48,24000), m=p(46,5000,**{PP:9000})), dict(s=S(19,**E))], R, 24000, HOME),
 ("D fam 50k + bro 18 sixth", 2024, [dict(f=p(48,30000), m=p(46,20000), k=p(18,**{NAE:True}), s=S(20))], None, 48870, HOME),
 ("SS fam 50k + 5k sacrificed", 2024, [dict(f=p(48,30000,pension_contributions_via_salary_sacrifice=5000), m=p(46,20000), s=S(19))], None, 45000, HOME),
 ("LONDON away flat", 2024, [dict(s=S(20))], None, 0, LON),
 ("GA fam 50k gift 1000", 2024, [dict(f=p(48,30000,gift_aid=1000), m=p(46,20000), s=S(19))], None, 50000, HOME),
 ("exact 25,000", 2024, [dict(f=p(48,15000), m=p(46,10000), s=S(19))], None, 25000, HOME),
 ("exact 25,006.91", 2024, [dict(f=p(48,15000), m=p(46,10006.91), s=S(19))], None, 25006.91, HOME),
 ("four parents' kids + bro18 8k 50k", 2024, [dict(f=p(48,30000), m=p(46,20000), x=p(18,8000), a=p(9), c=p(17), s=S(20))], None, 47740, HOME)
]

def test_named():
    if not True: return
    rows = ["home | main inc loan | head | fix | LAW inc loan | verdict"]
    for name, year, units, ten, linc, larr in NAMED:
        sim, names = build([dict(units=units, tenure=ten, region="LONDON" if name[:6] == "LONDON" else "NORTH_WEST")], year)
        res, model, ok, sp, onhead = versions(sim, year)
        i = names.index("0_s")
        law = loan(sim, year, [linc], [larr], [sp[i]], [True])[0]
        t = " | ".join(f"{res[v][0][i]:.0f} {res[v][2][i]:.0f}" for v in res)
        last = res["head" if "head" in res else "main"][2][i]
        bad = "FURTHER" if abs(last - law) > abs(res["main"][2][i] - law) + .5 else ("ok" if abs(last-law) < .5 else "off")
        rows.append(f"{name} | {t} | {linc} {law:.0f} | {bad}" + ("" if abs(model[i] - last) < .5 else f" MODEL {model[i]:.0f}")) 
    pytest.fail("\n".join(rows))

def draw(rng, ent, ten, roles, year):
    age = rng.choice([18,19,19,20,20,21,22,23,24,24]) if rng.random() < .92 else rng.randint(25, 30)
    region = rng.choice(["NORTH_WEST","LONDON","SOUTH_EAST","WEST_MIDLANDS"]) if rng.random() < .9 else rng.choice(["WALES","SCOTLAND","NORTHERN_IRELAND"])
    away = LON if region == "LONDON" else OUT
    kind = rng.choices(["fam_in","fam_sep","flat","couple","lodger"], [45,35,8,6,6])[0]
    tags, st = [kind], dict(age=age, in_HE=True)
    if rng.random() < .15: st["maintenance_loan_entitled_to_benefits"] = True
    if rng.random() < .05: st["employment_income"] = rng.choice([500, 6000]); tags.append("studpay")
    elif rng.random() < .05: st["savings_interest_income"] = 1500
    def earner(a):
        d = dict(age=a); t = rng.random()
        if a >= 66 or t < .08:
            d["private_pension_income" if a >= 55 else "property_income"] = rng.randrange(8000, 60000, 500)
        elif t < .72: d["employment_income"] = rng.randrange(10000, 60000, 500)
        elif t < .84: d["self_employment_income"] = rng.randrange(5000, 60000, 500)
        if t > .93: d.update(employment_income=rng.randrange(20000,60000,500), trading_loss=rng.randrange(1000,12000,500)); 
        if rng.random() < .35:
            e = d.get("employment_income", 0) + d.get("self_employment_income", 0)
            if e > 15000: d[rng.choice([PP, EP]) if d.get("employment_income") else PP] = rng.randrange(500, 9000, 500)
            elif rng.random() < .5: d[PP] = rng.choice([2000, 3600, 6000, 10000, 15000])
        if rng.random() < .1: d["gift_aid"] = 1000
        if rng.random() < .1 and "employment_income" in d: d["pension_contributions_via_salary_sacrifice"] = 3000
        return d
    U = []; law = dict(par=[], dep=0, arr=away, ind=age >= 25)
    if kind in ("fam_in", "fam_sep"):
        law["arr"] = HOME
        a1 = age + rng.randint(17, 44); par = {"f": earner(a1)}
        if rng.random() < .65: par["m"] = earner(max(age + 16, a1 + rng.choice([-24,-21,-9,-5,-2,0,3])))
        if rng.random() < .5:
            for d in par.values(): d["is_parent"] = True
        for d in par.values(): d["_c"] = True
        law["par"] = list(par); u = dict(par); own = []
        for j in range(rng.choice([0,0,1,1,2,3])):
            u[f"k{j}"] = dict(age=rng.randint(1, 17)); law["dep"] += 1
        if rng.random() < .3:
            a = rng.randint(18, 26)
            if a <= 19 and rng.random() < .5:
                u["x"] = {"age": a, NAE: True}; law["dep"] += 1; tags.append("sixth")
            else:
                b = dict(age=a, employment_income=rng.randrange(0, 30000, 500))
                if a >= 20 and rng.random() < .7: own.append({"x": dict(b, _c=True)}); 
                else: u["x"] = b; tags.append("sib_in")
        if rng.random() < .1:
            g = earner(a1 + rng.randint(20, 30))
            if rng.random() < .7: own.append({"g": dict(g, _c=True)}); tags.append("gp_own")
            else: u["g"] = g; tags.append("gp_in")
        if rng.random() < .08: own.append({"l": dict(earner(rng.randint(22, 60)), _c=True)}); tags.append("lodger")
        su = {"s": st}
        if rng.random() < .10 and age < 25:
            (st.update(is_parent=True) if rng.random() < .5 or roles == 9 else tags.append("noflag")); su["b"] = dict(age=0); law["ind"] = True; law["ownkid"] = 1; tags.append("ownbaby")
        if kind == "fam_in": u.update(su); U = [u] + own
        else: st["_c"] = True; U = [u] + own + [su]
    elif kind == "flat":
        U = [{f"q{j}": dict(age=rng.randint(18, 26), in_HE=True, _c=True)} for j in range(rng.randint(1, 3))] + [{"s": dict(st, _c=True)}]
        if rng.random() < .3: U = [{k: v for u in U for k, v in u.items()}]; tags.append("one_unit")
        law["ind"] = True
    elif kind == "couple":
        law["ind"] = True; law["mate"] = True
        U = [{"q": dict(earner(age + rng.randint(-3, 30)), _c=True), "s": dict(st, _c=True)}]
        if rng.random() < .4: U[0]["b"] = dict(age=1); st2 = U[0]["s"]; st2["is_parent"] = True; U[0]["q"]["is_parent"] = True; law["ownkid"] = 1
    else:
        law["ind"] = age >= 25; law["unknown"] = True
        U = [{"q": dict(earner(age + rng.randint(5, 45)), _c=True)}, {"s": dict(st, _c=True)}]
    for u in U:
        for n, d in u.items():
            c = d.pop("_c", False)
            if roles: d["is_claimant_or_partner"] = c
    if ent:
        for u in U:
            if "s" in u: u["s"][ARR] = law["arr"]
    return dict(units=U, tenure=ten, region=region), law, tags

def relief(d, E, age):
    if age >= 75: return 0
    pp, ep = d.get(PP, 0), d.get(EP, 0)
    return min(pp + ep, E + min(max(0, 3600 - E), pp))

@pytest.mark.parametrize("years", [(y, y + 1) for y in range(2015, 2031, 2)])
def test_drawn(years):
    c = collections.Counter(); ex = []; h = hashlib.sha256(); maxs = [0, 0]
    for g, (year, ent, ten, roles) in enumerate([(y, e, t, r) for y in years for e in (0, 1) for t in (None, "OWNED_OUTRIGHT", R) for r in (0, 1)]):
        rng = random.Random(f"g6d {year} {g}")
        D = [draw(rng, ent, ten, roles, year) for _ in range(30)]
        sim, names = build([d[0] for d in D], year)
        res, model, ok, sp, onhead = versions(sim, year)
        base = sim.calculate("net_income_before_trade_loss_relief", year) - (sim.calculate("salary_sacrifice_broad_base_haircut", year) if year > 2028 else 0)
        net = sim.calculate("net_income", year); mr = sim.calculate("pension_contributions_relief", year)
        te = sim.calculate("taxable_employment_income", year) + sim.calculate("taxable_self_employment_income", year)
        for k, (home, law, tags) in enumerate(D):
            flat = {n: d for u in home["units"] for n, d in u.items()}
            i = names.index(f"{k}_s"); st = flat["s"]
            h.update(f"{res['main'][2][i]:.0f},".encode())
            if not ok[i]: 
                c["not eligible"] += 1
                if any(abs(res[v][2][i]) > 0 for v in res): c["NATION MOVED"] += 1
                continue
            c["students"] += 1
            inc = 0
            if not law["ind"]:
                for n in law["par"]:
                    j = names.index(f"{k}_{n}"); d = flat[n]
                    r = relief(d, te[j], d["age"]); c["relief differs from model"] += abs(r - mr[j]) > 1
                    if set(d) <= {"age", "employment_income", "is_parent", "is_claimant_or_partner", PP, EP}: c["hand pay differs"] += abs(base[j] - d.get("employment_income", 0)) > 1
                    inc += max(0, base[j] - r)
                inc = max(0, inc - 1130 * law["dep"])
            elif law.get("mate"): inc = max(0, base[names.index(f"{k}_q")])
            inc = max(0, inc + net[i] - 1130 * law.get("ownkid", 0))
            L = loan(sim, year, [inc], [law["arr"]], [sp[i]], [True])[0]
            if not onhead: c["MAIN COPY DIFFERS"] += abs(model[i] - res["main"][2][i]) > .5; continue
            m, n, o = (res[v][2][i] for v in ("main", "head", "fix"))
            
            if abs(model[i] - n) > .5: c["model differs"] += 1; ex.append(f"MODEL {model[i]} own {n} inc {res['head'][0][i]} {res['head'][1][i]} special {sp[i]} y{year}") if c["model differs"] < 2 else 0
            if abs(o - L) > abs(m - L) + .5: c["FIX FURTHER"] += 1; c["fix further " + ("ownbaby" if "ownbaby" in tags else "gp" if "gp_in" in tags else "other")] += 1; ex.insert(0, f"FIXFUR ent{ent} {ten} roles{roles} {tags} {[[(a, d['age'], int(base[names.index(f'{k}_{a}')])) for a, d in u.items()] for u in home['units']]} inc {inc:.0f} loan {m:.0f}/{n:.0f}/{o:.0f} law {L:.0f}")
            moved = abs(n - m) > .5 or abs(res["head"][0][i] - res["main"][0][i]) > .5
            if "studpay" in tags: c["studpay"] += 1; c["studpay MOVED"] += moved
            c["moved"] += moved; c["loan up"] += n > m + .5; c["loan down"] += n < m - .5
            c["fix moved"] += abs(o - m) > .5
            if moved: c["moved, at law"] += abs(n - L) < 1.5
            if moved and (law.get("unknown") or tags[0] in ("flat", "couple", "lodger")): c["MOVED non-family"] += 1; ex.append(f"NONFAM {tags} {home} ")
            if n > m + .5 and tags[0] != "fam_in": c["up outside family"] += 1
            maxs = [max(maxs[0], n - m), min(maxs[1], n - m)]
            if abs(n - L) > abs(m - L) + .5:
                c["FURTHER"] += 1
                cl = sim.calculate("is_claimant_or_partner", year)
                got = {a for a, d in flat.items() if cl[names.index(f"{k}_{a}")] and a not in ("s", "l") and not (a in "xg" and any(len(u) == 1 and a in u for u in home["units"]))}
                cause = "ownbaby" if "ownbaby" in tags else "pens" if any(flat[a].get(PP, 0) + flat[a].get(EP, 0) > max(0, min(base[names.index(f"{k}_{a}")], mr[names.index(f"{k}_{a}")])) + 1 for a in law["par"]) else "claimants" if got != set(law["par"]) else "sixth" if "sixth" in tags else "OTHER"
                c["F:" + cause] += 1
                if cause != "OTHER": continue
                ages = [[f"{a}{d['age']}:{int(base[names.index(f'{k}_{a}')])}" + (f"-pens{d.get(PP,0)+d.get(EP,0)}" if d.get(PP,0)+d.get(EP,0) else "") + ("P" if d.get("is_parent") else "") for a, d in u.items()] for u in home["units"]]
                ex.append(f"  FUR ent{ent} {ten} roles{roles} {tags[1:]} {ages} inc m{res['main'][0][i]:.0f} h{res['head'][0][i]:.0f} L{inc:.0f} loan {m:.0f}/{o:.0f}/{n:.0f} law {L:.0f}")
    ab = {"students": "N", "not eligible": "ne", "relief differs from model": "rel", "hand pay differs": "hp", "model differs": "md"}
    head = f"Y{years} " + " ".join(f"{ab.get(k, k)}={int(v)}" for k, v in c.items()) + f" max {maxs[0]:.0f} {maxs[1]:.0f} hash {h.hexdigest()[:8]}"
    pytest.fail(head + "".join("\n" + x[:390] for x in ex[:4]), pytrace=False)

def patch(sim, ver):
    if ver == "installed": return
    for f, n in zip(load(ver, sim), (INC, ARR)):
        v = sim.tax_benefit_system.variables[n]
        for k in list(v.formulas): v.formulas[k] = f

