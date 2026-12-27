"""Throwaway comparison, not for merging."""
import collections, math, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import pytest
from zz_h1 import *
PP, EP = "personal_pension_contributions", "employee_pension_contributions"
SAV, DIV, NAE = "savings_interest_income", "dividend_income", "is_in_non_advanced_education"
R, O = "RENT_PRIVATELY", "OWNED_OUTRIGHT"
def relief(d, E, age):
    if age >= 75: return 0
    pp, ep = d.get(PP, 0), d.get(EP, 0)
    return min(pp + ep, E + min(max(0, 3600 - E), pp))
def steps(x, lo, s): return math.floor(round(max(0, round(float(x) * 100) - lo * 100) / (100 * s), 6))
def loan(p, x, arr, special):
    a = {HOME: "living_with_parents", OUT: "away_outside_london", LON: "away_in_london"}[arr]
    f = p.full_time
    if special: v = f.maximum_entitled_to_benefits[a] - steps(min(x, 42875), 25000, float(f.taper.entitled_to_benefits.first_stage[a])) - steps(x, 42875, float(f.taper.entitled_to_benefits.second_stage[a]))
    else: v = f.maximum[a] - steps(x, 25000, float(f.taper.not_entitled[a]))
    return max(v, f.minimum[a])
def draw(rng, g):
    # g: group facts about what is entered: ent, ten, roles, flag (is_parent), selfe
    age = rng.choice([18,18,19,19,20,20,21,22,23,24]) if rng.random() < .88 else rng.randint(25, 30)
    region = rng.choice(["NORTH_WEST","LONDON","SOUTH_EAST","WEST_MIDLANDS"]) if rng.random() < .93 else rng.choice(["WALES","SCOTLAND","NORTHERN_IRELAND"])
    away = LON if region == "LONDON" else OUT
    kind = rng.choices(["fam_in","fam_sep","alone","flat","couple"], [44,38,6,6,6])[0]
    tags, st = [kind], dict(age=age, in_HE=True, travel_grant_abroad_placement=True, travel_grant_eligible_expenses=3000)
    own_nonpay = 0; pay = 0
    t = rng.random()
    if t < .16: pay = rng.choice([1500, 5000, 6000, 9000, 14000, 26000]); st["employment_income"] = pay; tags.append("pay")
    elif t < .32: own_nonpay = rng.choice([600, 1500, 3600, 9000, 27000]); st[rng.choice([SAV, DIV])] = own_nonpay; tags.append("sav")
    if rng.random() < .22:
        st[PP if pay == 0 or rng.random() < .5 else EP] = rng.choice([300, 1000, 2880, 3600, 5000]); tags.append("pens")
    if own_nonpay and rng.random() < .1: st["trading_loss"] = 1000; tags.append("ownloss")
    adg = rng.random() < .2
    if adg: st["adult_dependants_grant_has_other_adult_dependant"] = True; st["adult_dependants_grant_other_adult_income"] = rng.choice([0, 3796, 3796.01])
    if g["inc"] and rng.random() < .5: pass
    def earner(a):
        d = dict(age=a); t = rng.random()
        if a >= 67: d["private_pension_income"] = rng.randrange(8000, 40000, 500)
        elif t < .72: d["employment_income"] = rng.choice([rng.randrange(8000, 60000, 500), rng.randrange(20000, 32000, 100)])
        elif t < .85: d["self_employment_income"] = rng.randrange(5000, 60000, 500)
        if "employment_income" in d and rng.random() < .12: d["trading_loss"] = rng.randrange(1000, 12000, 500)
        if rng.random() < .3:
            e = d.get("employment_income", 0) + d.get("self_employment_income", 0)
            if e > 15000: d[rng.choice([PP, EP]) if d.get("employment_income") else PP] = rng.randrange(500, 9000, 500)
            elif rng.random() < .5: d[PP] = rng.choice([2000, 3600, 6000])
        return d
    U = []; law = dict(par=[], dep=0, arr=away, ind=age >= 25, own=0)
    if age >= 25: tags.append("25+")
    if kind in ("fam_in", "fam_sep"):
        law["arr"] = HOME
        a1 = age + rng.randint(17, 42); par = {"f": earner(a1)}
        if rng.random() < .65: par["m"] = earner(max(age + 17, a1 + rng.choice([-9,-5,-2,0,3])))
        for d in par.values(): d["_c"] = True
        law["par"] = list(par); u = dict(par); own = []
        for j in range(rng.choice([0,0,0,1,1,2])):
            a = rng.randint(1, 17); u[f"k{j}"] = dict(age=a); law["dep"] += 1
            if a <= age - 15: tags.append("sib15")
            if a < 12 and rng.random() < .5: u[f"k{j}"]["childcare_expenses"] = 3000
        if rng.random() < .35:
            a = rng.randint(18, 24); how = rng.choice(["HE_own", "HE_in", "NAE_in", "idle_in", "work_in", "work_own"])
            x = dict(age=a)
            if how[:2] == "HE": x["in_HE"] = True
            if how[:3] == "NAE": x[NAE] = True
            if how[:4] == "work": x["employment_income"] = rng.randrange(9000, 30000, 500)
            if how[:4] != "work" and rng.random() < .85: law["dep"] += 1; tags.append("supp:" + how)
            else: tags.append("unsupp:" + how)
            if how[-3:] == "own": own.append({"x": dict(x, _c=True)})
            else: u["x"] = x
        su = {"s": st}
        if rng.random() < .12:
            st["childcare_grant_full_time_student"] = True; su["b"] = dict(age=0, childcare_expenses=4000); law["ind"] = True; law["own"] = 1; tags.append("ownbaby")
            if g["flag"]: st["is_parent"] = True
            else: tags.append("NOFLAG")
        if rng.random() < (.12 if g["selfe"] else .04) and age >= 21 and not law["own"]:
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
        law["ind"] = True; law["mate"] = True
        q = earner(age + rng.randint(-3, 12)); U = [{"q": dict(q, _c=True), "s": dict(st, _c=True)}]
        if rng.random() < .4: U[0]["b"] = dict(age=1); law["own"] = 1; tags.append("cbaby"); (U[0]["s"].update(is_parent=True), U[0]["q"].update(is_parent=True)) if g["flag"] else None
    for u in U:
        for n, d in u.items():
            c = d.pop("_c", False)
            if g["roles"]: d["is_claimant_or_partner"] = c
            if n == "s" and g["ent"]: d[ARR] = law["arr"]
    return dict(units=U, tenure=g["ten"], region=region), law, tags, (pay, own_nonpay)
def cause(tags, law, dropped=False):
    if "NOFLAG" in tags: return "baby not flagged"
    if "NOSELF" in tags: return "self not entered"
    if not ("ownbaby" in tags or "self" in tags):
        if "pens" in tags and dropped: return "student pension off old total" + ("+pay" if "pay" in tags else "") + ("+25" if "25+" in tags else "")
        if any(x.startswith("supp:") for x in tags): return "supported " + [x for x in tags if x.startswith("supp:")][0][5:]
    a = "student parent" if "ownbaby" in tags else "self entered" if "self" in tags else tags[0]
    return a + "".join("+" + x for x in ("25+", "pay", "pens", "ownloss") if x in tags)
def comp(years, seed, size=30, groups=9):
    c = collections.Counter(); ex = {}; big = {}
    for year in years:
        for gi in range(groups):
            rng = random.Random(f"{seed} {year} {gi}")
            g = dict(ent=rng.random() < .5, ten=rng.choice([None, O, R, R]), roles=rng.random() < .5, flag=rng.random() < .65, selfe=rng.random() < .5, inc=False)
            D = [draw(rng, g) for _ in range(size)]; homes = [d[0] for d in D]
            res = {v: results(homes, year, v, ("maintenance_loan_entitled_to_benefits", "maintenance_loan_eligible", "net_income_before_trade_loss_relief", "salary_sacrifice_broad_base_haircut", "pension_contributions_relief")) for v in ("main", "old", "installed", "fix")}
            names = res["main"][1]; H = {v: r[0] for v, r in res.items()}
            p = res["main"][2].tax_benefit_system.parameters(f"{year}-06-01").gov.dfe
            base = H["main"]["net_income_before_trade_loss_relief"]
            for k, (home, law, tags, (pay, nonpay)) in enumerate(D):
                flat = {a: d for u in home["units"] for a, d in u.items()}; i = names.index(f"{k}_s"); st = flat["s"]
                if not H["main"]["maintenance_loan_eligible"][i]:
                    c["not eligible"] += 1; c["NATION MOVED"] += any(H["installed"][v][i] != H["main"][v][i] for v in OUTS); continue
                c["students"] += 1
                def total(n):
                    d = flat[n]; j = names.index(f"{k}_{n}"); b = base[j] - (H["main"]["salary_sacrifice_broad_base_haircut"][j] if d.get("employment_income") else 0)
                    if set(d) <= {"age", "employment_income", "is_parent", "is_claimant_or_partner", PP, EP, "trading_loss"}: c["HAND PAY DIFFERS"] += abs(b - d.get("employment_income", 0)) > 1
                    e = d.get("employment_income", 0) + max(0, d.get("self_employment_income", 0) - 1000)
                    r = relief(d, e, d["age"]); c["HAND RELIEF DIFFERS"] += abs(r - H["main"]["pension_contributions_relief"][j]) > 1
                    return max(0, b - r)
                inc = 0
                if not law["ind"]: inc = sum(total(n) for n in law["par"]) - 1130 * law["dep"]
                elif law.get("mate"): inc = total("q")
                r = relief(st, pay, st["age"])
                inc = max(0, inc + max(0, nonpay - r) - 1130 * law["own"])
                special = bool(H["main"]["maintenance_loan_entitled_to_benefits"][i]) or bool(law["own"])
                L = loan(p.maintenance_loans, inc, law["arr"], special)
                T = max(0, 3000 - p.travel_grant.initial_contribution - steps(inc, 39796, 8.73))
                m, o, n, f = (H[v]["maintenance_loan"][i] for v in ("main", "old", "installed", "fix"))
                c["at law main"] += abs(m - L) < 1.01; c["at law head"] += abs(n - L) < 1.01; c["at law fix"] += abs(f - L) < 1.01
                c["head moved"] += abs(n - m) > .5; c["fix moved"] += abs(f - m) > .5
                if not ("pens" in tags or "self" in tags or "ownbaby" in tags): c["OTHERS DIFFER FROM 138a"] += abs(o - n) > .5 or abs(H["old"][INC][i] - H["installed"][INC][i]) > .5
                for v in ("installed", "fix"):
                    c["ADG DIFFERS " + v] += any(H[v]["adult_dependants_grant"] [names.index(f"{k}_{a}")] != H["main"]["adult_dependants_grant"][names.index(f"{k}_{a}")] for a in flat)
                    for q in ("childcare_grant", "parents_learning_allowance"):
                        d_ = H[v][q][i] - H["main"][q][i]
                        if abs(d_) > .5: c[f"{q[:3]} {'up' if d_ > 0 else 'DOWN'} {v[:4]}"] += 1; c[f"{q[:3]} moved NOT own baby {v[:4]}"] += not law["own"]
                    if abs(H[v]["travel_grant"][i] - T) > abs(H["main"]["travel_grant"][i] - T) + 1: c["TG FURTHER " + v[:4]] += 1
                    if "ownbaby" in tags:
                        cc = lambda w: abs(H[w]["childcare_grant"][i] - 3400)
                        c["CCG FURTHER " + v[:4]] += cc(v) > cc("main") + .5; c["CCG nearer " + v[:4]] += cc(v) < cc("main") - .5
                    x = H[v]["maintenance_loan"][i]
                    if abs(x - L) > abs(m - L) + .5:
                        q = f"{v[:4]}: " + cause(tags, law, o == m and H[v][INC][i] < H["main"][INC][i]); c["FURTHER " + v[:4]] += 1; c[q] += 1
                        s = f"{q} | y{year} {''.join(k2[0] + str(int(v2)) if not isinstance(v2, str) else v2[0] for k2, v2 in g.items() if v2 is not None)} " + " / ".join(",".join(f"{a}{d['age']}:" + "+".join(str(v3) for k3, v3 in d.items() if k3 in ("employment_income", "self_employment_income", "private_pension_income", SAV, DIV)) + (f"-p{d.get(PP,0)+d.get(EP,0)}" if d.get(PP,0)+d.get(EP,0) else "") + (f"-l{d['trading_loss']}" if "trading_loss" in d else "") for a, d in u.items()) for u in home["units"]) + f" | {m:.0f}/{o:.0f}/{n:.0f}/{f:.0f}/L{L:.0f} inc {H['main'][INC][i]:.0f}/{H['installed'][INC][i]:.0f}/{H['fix'][INC][i]:.0f}/{inc:.0f}"
                        w = abs(x - L) - abs(m - L)
                        if w > big.get(q, 0): big[q] = w; ex[q] = s
    return c, big, ex
@pytest.mark.parametrize("part", range(8))
def test_drawn(part):
    c, big, ex = comp((2015 + 2 * part, 2016 + 2 * part), "h1d", groups=7)
    import json
    s = json.dumps({k: int(v) for k, v in c.items() if v}).replace("installed", "inst")
    out = ["@J" + s[i:i + 370] for i in range(0, len(s), 370)]
    pytest.fail(f"PART {part}\n" + "\n".join(out) + "".join(f"\n+{big[q]:.0f} {ex[q]}"[:398] for q in sorted(ex, key=lambda q: (q[0] == "i", -big[q]))[:3]), pytrace=False)


@pytest.mark.parametrize("entry", ["none", INC, "adult_dependants_grant_household_income", SELF])
def test_adg(entry):
    from collections import Counter
    c = Counter()
    for year in range(2015, 2031):
        rng = random.Random(f"adg {year} {entry}"); D = []
        g = dict(ent=rng.random() < .5, ten=rng.choice([None, O, R]), roles=rng.random() < .5, flag=True, selfe=False, inc=False)
        for _ in range(25):
            h = draw(rng, g)[0]; s = [u["s"] for u in h["units"] if "s" in u][0]
            s["adult_dependants_grant_has_other_adult_dependant"] = True; s["adult_dependants_grant_other_adult_income"] = 0
            if entry != "none": s[entry] = rng.choice([True, False]) if entry == SELF else rng.choice([0, 9000, 15000, 30000])
            D.append(h)
        a, names, _ = results(D, year, "main"); b, _, _ = results(D, year, "installed")
        c["people"] += len(names); c["with grant"] += (a["adult_dependants_grant"] > 0).sum(); c["differ"] += (a["adult_dependants_grant"] != b["adult_dependants_grant"]).sum()
    pytest.fail(f"ADG {entry}: {dict(c)}", pytrace=False)
