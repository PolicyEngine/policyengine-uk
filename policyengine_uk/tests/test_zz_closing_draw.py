"""Throwaway comparison, not for merging. It prints its results and fails on purpose."""
import collections, json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import pytest
from zz_h1 import *
from zz_law import *
PP, EP = "personal_pension_contributions", "employee_pension_contributions"
SAV, DIV, NAE = "savings_interest_income", "dividend_income", "is_in_non_advanced_education"
R, O = "RENT_PRIVATELY", "OWNED_OUTRIGHT"
FT, CARE, LOSS = "childcare_grant_full_time_student", "childcare_expenses", "trading_loss"
CCQ = "childcare_grant_uses_qualifying_provider"
SPARE = ("maintenance_loan_entitled_to_benefits", "maintenance_loan_eligible", "net_income_before_trade_loss_relief", "salary_sacrifice_broad_base_haircut")
def earner(rng, a):
    d = dict(age=a); t = rng.random()
    if a >= 67: d["private_pension_income"] = rng.randrange(8000, 40000, 500)
    elif t < .72: d["employment_income"] = rng.choice([rng.randrange(8000, 60000, 500), rng.randrange(20000, 32000, 100)])
    elif t < .85: d["self_employment_income"] = rng.randrange(5000, 60000, 500)
    if "employment_income" in d and rng.random() < .12: d[LOSS] = rng.randrange(1000, 12000, 500)
    if rng.random() < .3:
        e = d.get("employment_income", 0) + d.get("self_employment_income", 0)
        if e > 15000: d[rng.choice([PP, EP]) if d.get("employment_income") else PP] = rng.randrange(500, 9000, 500)
        elif rng.random() < .5: d[PP] = rng.choice([2000, 3600, 6000])
    return d
def draw(rng, g):
    # g holds what is entered for the whole group: ent residence, ten tenure, roles, flag is_parent, selfe self-support
    age = rng.choice([18,18,19,19,20,20,21,22,23,24]) if rng.random() < .82 else rng.randint(25, 32)
    region = rng.choice(["NORTH_WEST","LONDON","SOUTH_EAST","WEST_MIDLANDS"]) if rng.random() < .93 else rng.choice(["WALES","SCOTLAND","NORTHERN_IRELAND"])
    away = LON if region == "LONDON" else OUT
    kind = rng.choices(["fam_in","fam_sep","alone","flat","couple"], [46,40,5,4,5])[0]
    tags, st = [kind], dict(age=age, in_HE=True, travel_grant_abroad_placement=True, travel_grant_eligible_expenses=3000)
    nonpay = pay = 0; t = rng.random()
    if t < .18: pay = rng.choice([1500, 5000, 6000, 9000, 14000, 26000]); st["employment_income"] = pay; tags.append("pay")
    elif t < .38: nonpay = rng.choice([600, 1500, 3600, 9000, 27000]); st[rng.choice([SAV, DIV])] = nonpay; tags.append("sav")
    if rng.random() < .25: st[PP if pay == 0 or rng.random() < .5 else EP] = rng.choice([300, 1000, 2880, 3600, 5000]); tags.append("pens")
    if (nonpay or pay) and rng.random() < .15: st[LOSS] = rng.choice([1000, 3000, max(nonpay, pay)]); tags.append("ownloss")
    if rng.random() < .2: st["adult_dependants_grant_has_other_adult_dependant"] = True; st["adult_dependants_grant_other_adult_income"] = rng.choice([0, 3796, 3796.01])
    U = []; law = dict(par=[], dep=0, arr=away, ind=age >= 25, own=0, mate=False)
    if age >= 25: tags.append("25+")
    if kind in ("fam_in", "fam_sep"):
        law["arr"] = HOME
        a1 = age + rng.randint(17, 42); par = {"f": earner(rng, a1)}
        if rng.random() < .65: par["m"] = earner(rng, max(age + 17, a1 + rng.choice([-9,-5,-2,0,3])))
        for d in par.values(): d["_c"] = True
        law["par"] = list(par); u = dict(par); own = []
        for j in range(rng.choice([0,0,0,1,1,2])):
            a = rng.randint(1, 17); u[f"k{j}"] = dict(age=a); law["dep"] += 1
            if a <= age - 15: tags.append("sib15")
            if a < 12 and rng.random() < .5: u[f"k{j}"][CARE] = 3000
        for j in range(rng.choice([0,0,0,1,1,2])):
            a = rng.randint(18, 26); how = rng.choice(["HE_own", "HEpay_own", "HE_in", "HEpay_in", "NAE_in", "NAE_own", "idle_in", "idle_own", "work_in", "work_own"])
            x = dict(age=min(a, 19) if how[:3] == "NAE" else a)
            if how[:2] == "HE": x["in_HE"] = True
            if how[:3] == "NAE": x[NAE] = True
            if "pay" in how: x["employment_income"] = rng.choice([1500, 3000, 6000])
            if how[:4] == "work": x["employment_income"] = rng.randrange(9000, 30000, 500)
            # A person who lives off something else is listed in a unit of their own (NAE_own); the rest are mostly supported.
            if how[:4] != "work" and rng.random() < (.3 if how == "NAE_own" else .85): law["dep"] += 1; tags.append("supp:" + how)
            else: tags.append("unsupp:" + how)
            if how[-3:] == "own": own.append({f"x{j}": dict(x, _c=True)})
            else: u[f"x{j}"] = x
        su = {"s": st}
        if rng.random() < .15:
            st[FT] = st[CCQ] = True; law["ind"] = True; tags.append("ownbaby")
            for j in range(rng.choice([1, 1, 2])): su[f"b{j}"] = {"age": 0, CARE: 4000 - 2000 * j}; law["own"] += 1
            if law["own"] == 2: tags.append("two")
            if g["flag"]: st["is_parent"] = True
            else: tags.append("NOFLAG")
        if rng.random() < (.15 if g["selfe"] else .02) and age >= 21 and not law["own"]:
            law["ind"] = True; tags.append("self")
            if g["selfe"]: st[SELF] = True
            else: tags.append("NOSELF")
        if g["flag"] and rng.random() < .9:
            for d in par.values(): d["is_parent"] = True
        if kind == "fam_in": u.update(su); U = [u] + own
        else: st["_c"] = True; U = [u] + own + [su]
    elif kind == "alone": law["ind"] = True; U = [{"s": dict(st, _c=True)}]
    elif kind == "flat": law["ind"] = True; U = [{f"q{j}": dict(age=rng.randint(18, 26), in_HE=True, _c=True)} for j in range(rng.randint(1, 3))] + [{"s": dict(st, _c=True)}]
    else:
        law["ind"] = law["mate"] = True
        q = earner(rng, age + rng.randint(-3, 12)); U = [{"q": dict(q, _c=True), "s": dict(st, _c=True)}]
        if rng.random() < .4:
            U[0]["b0"] = dict(age=1); law["own"] = 1; tags.append("cbaby")
            if g["flag"]: U[0]["s"]["is_parent"] = U[0]["q"]["is_parent"] = True
    for u in U:
        for n, d in u.items():
            c = d.pop("_c", False)
            if g["roles"]: d["is_claimant_or_partner"] = c
            if n == "s" and g["ent"]: d[ARR] = law["arr"]
    return dict(units=U, tenure=g["ten"], region=region), law, tags, (pay, nonpay)
def show(home):
    S = ("employment_income", "self_employment_income", "private_pension_income", SAV, DIV)
    return " / ".join(",".join(f"{a}{d['age']}:" + "+".join(str(v) for k, v in d.items() if k in S) + (f"-p{d.get(PP,0)+d.get(EP,0)}" if d.get(PP, 0) + d.get(EP, 0) else "") + (f"-l{d[LOSS]}" if LOSS in d else "") for a, d in u.items()) for u in home["units"])
def comp(years, seed, size=30, groups=10):
    c = collections.Counter(); lines = []; best = {}
    for year in years:
        for gi in range(groups):
            rng = random.Random(f"{seed} {year} {gi}")
            g = dict(ent=rng.random() < .5, ten=rng.choice([None, O, R, R]), roles=rng.random() < .5, flag=rng.random() < .65, selfe=rng.random() < .5)
            D = [draw(rng, g) for _ in range(size)]; homes = [d[0] for d in D]
            res = {v: results(homes, year, v, SPARE) for v in ("main", "installed", "fix")}
            names = res["main"][1]; H = {v: r[0] for v, r in res.items()}; m, n = H["main"], H["installed"]
            p = res["main"][2].tax_benefit_system.parameters(f"{year}-06-01").gov.dfe
            for q in OUTS + (INC,):
                for d in (n[q] - m[q]).tolist():
                    if abs(d) > .5:
                        w = "MOVE " + q + (" up" if d > 0 else " down"); c[w] += 1; best[w] = max(best.get(w, 0), round(abs(d)))
            c["people"] += len(names); c["with ADG"] += int((m["adult_dependants_grant"] > 0).sum())
            for k, (home, law, tags, (pay, nonpay)) in enumerate(D):
                flat = {a: d for u in home["units"] for a, d in u.items()}; ix = {a: names.index(f"{k}_{a}") for a in flat}; i = ix["s"]
                c["ADG differs"] += any(n["adult_dependants_grant"][j] != m["adult_dependants_grant"][j] for j in ix.values())
                if not m["maintenance_loan_eligible"][i]:
                    c["other nations"] += 1; c["OTHER NATION MOVED"] += any(abs(n[v][j] - m[v][j]) > .001 for v in OUTS + (INC,) for j in ix.values()); continue
                c["students"] += 1
                def total(a):
                    d = flat[a]; j = ix[a]; b = m[SPARE[2]][j] - (m[SPARE[3]][j] if d.get("employment_income") else 0)
                    return max(0, b - relief(d))
                inc = sum(total(a) for a in law["par"]) - 1130 * law["dep"] if not law["ind"] else total("q") if law["mate"] else 0
                inc = max(0, inc + max(0, nonpay - relief(flat["s"])) - 1130 * law["own"])
                L = loan(p.maintenance_loans, inc, law["arr"], bool(m[SPARE[0]][i]) or bool(law["own"]))
                law_of = dict(maintenance_loan=L, travel_grant=max(0, 3000 - p.travel_grant.initial_contribution - steps(inc, 39796, 8.73)))
                if "ownbaby" in tags: law_of["childcare_grant"] = .85 * (4000 + 2000 * (law["own"] - 1))
                for q, x in law_of.items():
                    tol = 1.01 if q == "travel_grant" else .5
                    a, b, f = (abs(H[v][q][i] - x) for v in ("main", "installed", "fix")); s = q[:3]
                    c[s + (" further" if b > a + tol else " nearer" if b < a - tol else " equal")] += 1
                    c[s + " at law main"] += a < 1.01; c[s + " at law now"] += b < 1.01; c[s + " at law reader's fix"] += f < 1.01; c[s + " reader's fix further"] += f > a + tol
                    if b > a + tol or (f > a + tol and q == "maintenance_loan"):
                        why = "NOSELF" if "NOSELF" in tags else ",".join(t for t in tags if t not in ("sav", "sib15"))
                        c[f"{s} why: " + why] += b > a + tol
                        lines.append(f"{'NOW' if b > a + tol else 'READER'} {s} {why} y{year} {''.join(z[0] + (str(int(w)) if not isinstance(w, str) else w[0]) for z, w in g.items() if w is not None)} {show(home)} | {H['main'][q][i]:.0f}/{H['fix'][q][i]:.0f}/{H['installed'][q][i]:.0f}/L{x:.0f} inc {m[INC][i]:.0f}/{H['fix'][INC][i]:.0f}/{n[INC][i]:.0f}/{inc:.0f}")
    return c, best, lines
def report(part, c, best, lines):
    s = json.dumps({**{k: int(v) for k, v in c.items() if v}, "MAX": {k: int(v) for k, v in best.items()}})
    out = ["@J" + s[i:i + 370] for i in range(0, len(s), 370)]
    lines.sort(key=lambda x: (x[:3] != "NOW", "NOSELF" in x))
    pytest.fail(f"PART {part}\n" + "\n".join(out) + "\n" + "\n".join(x[:395] for x in lines[:7]), pytrace=False)
