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
    onhead = "dependent_child_deduction" in par("2024-01-01").gov.dfe.maintenance_loans.household_income._children if hasattr(par("2024-01-01").gov.dfe.maintenance_loans.household_income, "_children") else True
    for v in ("main", "head", "fix") if onhead else ("main",):
        fi, fa = load(v, sim)
        inc = supplied(sim, INC, per)
        if inc is None: inc = fi(pop, per, par)
        a = supplied(sim, ARR, per)
        a = fa(pop, per, par) if a is None else a
        a = [str(getattr(x, "name", x)) for x in (a.decode() if hasattr(a, "decode") else a)]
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
 ("P2-1a ent 26k kid10", 2024, [dict(m=p(48,26000), k=p(10)), dict(s=S(**E))], R, 24870, HOME),
 ("P2-2a fam 50k bro18 8k", 2024, [dict(f=p(48,30000), m=p(46,20000), b=p(18,8000), s=S(19))], None, 50000, HOME),
 ("P2-3a fam 50k pens 8k", 2024, [dict(f=p(48,30000,**{PP:8000}), m=p(46,20000), s=S(19))], None, 42000, HOME),
 ("A1 fam pension inc 50k, SIPP 12k", 2024, [dict(f=p(62,private_pension_income=50000,**{PP:12000}), m=p(52,0), s=S(19))], None, 46400, HOME),
 ("A1b fam, wife no pay SIPP 12k", 2024, [dict(f=p(48,50000), m=p(46,0,**{PP:12000}), s=S(19))], None, 50000, HOME),
 ("A1c fam, wife no pay SIPP 3.6k", 2024, [dict(f=p(48,50000), m=p(46,0,**{PP:3600}), s=S(19))], None, 50000, HOME),
 ("A2 fam age 76 pens 50k SIPP 12k", 2024, [dict(f=p(76,private_pension_income=50000,**{PP:12000}), m=p(58,0), s=S(19))], None, 50000, HOME),
 ("A3 ent landlord 50k SIPP 12k", 2024, [dict(f=p(60,private_pension_income=50000,**{PP:12000})), dict(s=S(**E))], R, 46400, HOME),
 ("B parents 62 20k + 40 30k", 2024, [dict(f=p(62,20000), m=p(40,30000), s=S(19))], None, 50000, HOME),
 ("B2 same flagged is_parent", 2024, [dict(f=p(62,20000,is_parent=True), m=p(40,30000,is_parent=True), s=S(19))], None, 50000, HOME),
 ("B3 ent, parents 62 + 40", 2024, [dict(f=p(62,20000), m=p(40,30000)), dict(s=S(**E))], R, 50000, HOME),
 ("C gran70 12k mum45 38k", 2024, [dict(g=p(70,private_pension_income=12000), m=p(45,38000), s=S(20))], None, 38000, HOME),
 ("C2 same, mum flagged", 2024, [dict(g=p(70,private_pension_income=12000), m=p(45,38000,is_parent=True), s=S(20))], None, 38000, HOME),
 ("C3 gran 50k mum45 0", 2024, [dict(g=p(70,private_pension_income=50000), m=p(45,0), s=S(20))], None, 0, HOME),
 ("D ent 26k sib18 sixth form", 2024, [dict(m=p(48,26000), k=p(18,**{NAE:True})), dict(s=S(**E))], R, 24870, HOME),
 ("D2 same, mum flagged", 2024, [dict(m=p(48,26000,is_parent=True), k=p(18,**{NAE:True})), dict(s=S(**E))], R, 24870, HOME),
 ("E ent 26k two students (if dep)", 2024, [dict(m=p(48,26000)), dict(b=S(19,**E)), dict(s=S(**E))], R, 24870, HOME),
 ("F mum40 30k son22 20k stud19 fam", 2024, [dict(m=p(40,30000), b=p(22,20000), s=S(19))], None, 30000, HOME),
 ("F2 same, mum flagged", 2024, [dict(m=p(40,30000,is_parent=True), b=p(22,20000), s=S(19))], None, 30000, HOME),
 ("F3 roles", 2024, [dict(m=CL(p(40,30000),True), b=CL(p(22,20000),False), s=CL(S(19),False))], None, 30000, HOME),
 ("F4 ent mum40 26k son22 20k one unit", 2024, [dict(m=p(40,26000), b=p(22,20000)), dict(s=S(19,**E))], R, 26000, HOME),
 ("G partner46 46k stud24 baby1", 2024, [dict(m=p(46,46000), s=S(24), k=p(1))], None, 44870, OUT),
 ("J2 ANI 50k father only", 2024, [dict(f=p(48,30000,adjusted_net_income=50000), m=p(46,20000), s=S(19))], None, 50000, HOME),
 ("AB partner21 15k in fam", 2024, [dict(f=p(48,30000), m=p(46,20000), s=S(22), q=p(21,15000))], None, 50000, HOME),
 ("AF 2029 fam 50k", 2029, [dict(f=p(48,30000), m=p(46,20000), s=S(19))], None, 50000, HOME),
 ("2015 fam 50k kid", 2015, [dict(f=p(48,30000), m=p(46,20000), k=p(9), s=S(19))], None, 48870, HOME),
 ("B4 62 20k+40 30k rent", 2024, [dict(f=p(62,20000), m=p(40,30000), s=S(19))], R, 50000, HOME),
 ("B5 67 8.5k+43 34.5k kid rent", 2024, [dict(f=p(67,8500), m=p(43,34500), k=p(7), s=S(19))], R, 41870, HOME),
 ("C4 gran 70 12k mum45 38k rent", 2024, [dict(g=p(70,private_pension_income=12000), m=p(45,38000), s=S(20))], R, 38000, HOME),
 ("C5 gran 70 50k mum45 0 rent", 2024, [dict(g=p(70,private_pension_income=50000), m=p(45,0), s=S(20))], R, 0, HOME),
 ("G2 partner46 46k stud24 baby rent", 2024, [dict(m=p(46,46000), s=S(24), k=p(1))], R, 44870, OUT),
 ("G3 same baby flagged parents", 2024, [dict(m=p(46,46000,is_parent=True), s=S(24,is_parent=True), k=p(1))], R, 44870, OUT),
 ("F5 mum38 30k son20 12k son18(stud)", 2024, [dict(m=p(38,30000), b=p(20,12000), s=S(18))], R, 30000, HOME),
 ("A4 mum 45 pay 6k, 9k SIPP, dad 48k", 2024, [dict(f=p(50,48000), m=p(45,6000,**{PP:9000}), s=S(19))], None, 48000, HOME),
 ("A5 dad 48 self-emp loss yr, 40k rent, SIPP 14k", 2024, [dict(f=p(48,property_income=51000,**{PP:14000}), m=p(47), s=S(19))], None, 46400, HOME),
 ("Step-mum 31, dad 48", 2024, [dict(f=p(48,30000), m=p(31,20000), s=S(19))], None, 50000, HOME),
 ("two students in fam 50k", 2024, [dict(f=p(48,30000), m=p(46,20000), b=S(21), s=S(19))], None, 50000, HOME),
]

def test_named():
    rows = ["home | main inc loan | head | fix | LAW inc loan | verdict"]
    for name, year, units, ten, linc, larr in NAMED:
        sim, names = build([dict(units=units, tenure=ten)], year)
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
        if rng.random() < .06 and age < 25:
            st["is_parent"] = True; su["b"] = dict(age=0); law["ind"] = True; law["ownkid"] = 1; tags.append("ownbaby")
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
        rng = random.Random(f"g6b {year} {g}")
        D = [draw(rng, ent, ten, roles, year) for _ in range(20)]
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
            if not onhead: continue
            m, n, o = (res[v][2][i] for v in ("main", "head", "fix"))
            
            if abs(model[i] - n) > .5: c["model differs"] += 1; ex.append(f"MODEL {model[i]} own {n} inc {res['head'][0][i]} {res['head'][1][i]} special {sp[i]} y{year}") if c["model differs"] < 2 else 0
            if abs(o - L) > abs(m - L) + .5: c["FIX FURTHER"] += 1; ex.insert(0, f"FIXFUR ent{ent} {ten} roles{roles} {tags} {[[(a, d['age'], int(base[names.index(f'{k}_{a}')])) for a, d in u.items()] for u in home['units']]} inc {inc:.0f} loan {m:.0f}/{n:.0f}/{o:.0f} law {L:.0f}")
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
                ages = [[f"{a}{d['age']}:{int(base[names.index(f'{k}_{a}')])}" + (f"-pens{d.get(PP,0)+d.get(EP,0)}" if d.get(PP,0)+d.get(EP,0) else "") + ("P" if d.get("is_parent") else "") for a, d in u.items()] for u in home["units"]]
                ex.append(f"  FUR ent{ent} {ten} roles{roles} {tags[1:]} {ages} inc m{res['main'][0][i]:.0f} h{res['head'][0][i]:.0f} L{inc:.0f} loan {m:.0f}/{o:.0f}/{n:.0f} law {L:.0f}")
    ab = {"students": "N", "not eligible": "ne", "relief differs from model": "rel", "hand pay differs": "hp", "model differs": "md"}
    head = f"Y{years} " + " ".join(f"{ab.get(k, k)}={int(v)}" for k, v in c.items()) + f" max {maxs[0]:.0f} {maxs[1]:.0f} hash {h.hexdigest()[:8]}"
    pytest.fail(head + "".join("\n" + x[:390] for x in ex[:8]), pytrace=False)

def patch(sim, ver):
    if ver == "installed": return
    for f, n in zip(load(ver, sim), (INC, ARR)):
        v = sim.tax_benefit_system.variables[n]
        for k in list(v.formulas): v.formulas[k] = f

def test_other():
    out = []
    rng = random.Random(5); D = [draw(rng, 0, None, 0, 2025)[0] for _ in range(300)]
    names = ("universal_credit", "housing_benefit", "council_tax_benefit", "income_tax", "household_net_income", "hbai_household_net_income", "maintenance_loan")
    def go(ver, order, year=2025):
        sim, _ = build(D, year); patch(sim, ver); t = time.time(); r = {}
        for n in order: r[n] = np.asarray(sim.calculate(n, year)).astype(float)
        return r, time.time() - t
    try:
        a, _ = go("installed", names); b, _ = go("installed", names[::-1]); m, _ = go("main", names)
        out.append("order of calculation: " + " ".join(f"{n}:{abs(a[n] - b[n]).max():.3f}" for n in names))
        out.append("main against installed, people or homes moved: " + " ".join(f"{n}:{(abs(a[n] - m[n]) > .5).sum()}" for n in names))
    except Exception as e: out.append(repr(e)[:300])
    T = collections.defaultdict(list)
    for _ in range(4):
        for ver in ("main", "head"):
            T[ver, "loan"].append(go(ver, ("maintenance_loan",))[1]); T[ver, "all"].append(go(ver, ("household_net_income", "maintenance_loan"))[1])
    out.append("seconds, best of 4: " + " ".join(f"{k}:{min(v):.3f}" for k, v in T.items()))
    # grants, reforms
    def one(units, ten, var, reform=None, year=2024):
        r = []
        for ver in ("main", "installed"):
            h = {}; 
            sim, nm = build([dict(units=units, tenure=ten)], year)
            if reform:
                S_ = sim; 
                from policyengine_core.reforms import Reform
                sim = Simulation(situation=SIT[0], reform=reform)
            patch(sim, ver); r.append(float(sim.calculate(var, year)[nm.index("0_s")]))
        return r
    tg = dict(travel_grant_abroad_placement=True, travel_grant_eligible_expenses=3000)
    out.append(f"travel ent 45k {one([dict(m=p(60,45000)), dict(s=S(**E, **tg))], R, 'travel_grant')}")
    out.append(f"travel fam 50k pens 8k {one([dict(f=p(48,30000,**{PP:8000}), m=p(46,20000), s=S(19, **tg))], None, 'travel_grant')}")
    from policyengine_uk import CountryTaxBenefitSystem
    s2 = dict(people=dict(f={"age":{2024:48},"employment_income":{2024:30000}}, m={"age":{2024:46},"employment_income":{2024:20000}}, k={"age":{2024:9}}, s={"age":{2024:22},"in_HE":{2024:True}}), benunits=dict(b=dict(members=["f","m","k","s"])), households=dict(h=dict(members=["f","m","k","s"], region={2024:"NORTH_WEST"})))
    q = "gov.dfe.maintenance_loans."
    for nm, rf in (("none", None), ("deduction 0", {q+"household_income.dependent_child_deduction": {"2024-01-01.2030-12-31": 0}}), ("deduction 5000", {q+"household_income.dependent_child_deduction": {"2024-01-01.2030-12-31": 5000}}), ("independent at 22", {q+"independent_student_age": {"2024-01-01.2030-12-31": 22}})):
        try:
            sim = Simulation(situation=s2, **(dict(reform=rf) if rf else {})); out.append(f"reform {nm}: {sim.calculate('maintenance_loan', 2024)[3]} {sim.calculate(INC, 2024)[3]}")
        except Exception as e: out.append(f"reform {nm} {e!r}"[:300])
    ag = sim.tax_benefit_system.parameters("2026-06-01").gov.dfe.adult_dependants_grant
    out.append(str(ag)[:700].replace("\n", " "))
    pytest.fail("\n".join(x[:390] for x in out), pytrace=False)
