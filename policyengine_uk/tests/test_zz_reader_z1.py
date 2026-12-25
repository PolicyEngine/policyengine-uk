import random, pytest, collections
from policyengine_uk import Simulation
W = {2016: 85.80, 2021: 93.40, 2026: 119.35}
HI = {"basic_old": 184.90, "new": 241.30, "incapacity_benefit": 247.25, "maternity_allowance": 194.32, "jsa_contrib": 95.55, "esa_contrib": 145.90, "widowed_parents_allowance": 156.65, "war_widows_pension": 188.15}
def sims(people, year):
    n = [f"p{i}" for i in range(len(people))]
    return Simulation(situation={"people": {k: {a: {year: b} for a, b in p.items()} for k, p in zip(n, people)}, "benunits": {"b"+k: {"members": [k]} for k in n}, "households": {"h"+k: {"members": [k]} for k in n}}).calculate("sda", year)
def key(n): return "state_pension_reported" if n in ("basic_old", "new") else n
def wk(n): return {"basic_old": "sda_state_pension_weeks", "new": "sda_state_pension_weeks"}.get(n, f"sda_{n}_weeks")
def test_law():
    y = 2026; w = W[y]; L = []
    # A. steady all year, no weeks entered (how a survey or web household looks)
    for n, hi in HI.items():
        if n == "maternity_allowance": continue
        row = []; ps = []
        rates = [20, 50, 80, 100, 119.35, 140, hi]
        for r in rates: ps.append({"age": 85 if n == "basic_old" else 72 if n == "new" else 50, "sda_reported": 1, key(n): round(r*52, 2)})
        got = sims(ps, y)
        L.append(f"ZZA {n}: " + " ".join(f"{r}/w law {max(0,w-r)*52:.0f} got {g:.0f};" for r, g in zip(rates, got)))
    r = random.Random(1); ps = []; law = []; desc = []
    for _ in range(600):   # pensioner with old pension + war widow's pension, steady
        a, b = r.uniform(10, 184), r.choice([r.uniform(10, 188), 188.15])
        ps.append({"age": r.choice([80, 88]), "sda_reported": 1, "state_pension_reported": round(a*52, 2), "war_widows_pension": round(b*52, 2)}); law.append(max(0, w-a-b)*52); desc.append((round(a), round(b)))
    got = sims(ps, y); e = [(round(float(g-l)), d) for g, l, d in zip(got, law, desc)]
    L.append(f"ZZB two steady undated: exact {sum(abs(x)<2 for x,_ in e)} over {sum(x>=2 for x,_ in e)} under {sum(x<=-2 for x,_ in e)} max {max(e)} min {min(e)} worse than main {sum(abs(x) > w*52-l+2 for (x,_),l in zip(e,law))}")
    # C. dated: 1 to 3 benefits, constant rates, random intervals
    for mode in ("union", "own", "both"):
        for k in (1, 2, 3):
            ps = []; law = []; desc = []
            for _ in range(250):
                ns = r.sample([n for n in HI if n != "basic_old"], k); days = [w]*52; p = {"age": 66, "sda_reported": 1}; used = [0]*52; ded = [0.0]*52
                for n in ns:
                    d = r.randint(1, 39 if n == "maternity_allowance" else 52); s = r.randint(0, 52-d); rate = r.uniform(.1, 1)*HI[n]
                    p[key(n)] = rate*d
                    if mode != "union": p[wk(n)] = d
                    for t in range(s, s+d): used[t] = 1; ded[t] += rate
                if mode != "own": p["sda_overlapping_benefit_weeks"] = sum(used)
                ps.append(p); law.append(sum(max(0, w-x) for x in ded)); desc.append(ns)
            got = sims(ps, y); e = [float(g-l) for g, l in zip(got, law)]
            L.append(f"ZZC {mode} {k}: exact {sum(abs(x)<.05 for x in e)}/250 mean abs {sum(map(abs,e))/250:.0f} over {max(e):.0f} under {min(e):.0f} further than main {sum(abs(x) > w*52-l+.05 for x,l in zip(e,law))}")
    # D. nobody without a report; year table of the full rate
    for yy in (2015, 2016, 2017, 2019, 2022, 2025, 2027, 2030): L.append(f"ZZD {yy} {sims([{'age':50,'sda_reported':1},{'age':50}], yy).tolist()}")
    pytest.fail("\n".join(L))
