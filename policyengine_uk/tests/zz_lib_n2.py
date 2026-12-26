"""Throwaway comparison, not for merging."""
import os, pickle, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pytest
MAIN = "6c0385914294ec17b1383a657db6980a1acd464f"
HERE = Path(__file__).resolve(); ROOT = HERE.parents[2]; W = HERE.parent / "zz_worker_n2.py"; T = Path("/tmp/zz")
PV = ["income_tax", "income_tax_before_winter_fuel_payment_charge", "capital_gains_tax", "makes_marriage_allowance_election",
      "uses_property_allowance", "gift_aid_charge", "personal_allowance", "allowances", "income_tax_pre_charges", "capped_mcad",
      "marriage_allowance_tax_reduction", "property_finance_cost_relief", "meets_marriage_allowance_income_conditions",
      "married_couples_allowance", "adjusted_net_income", "taxable_dividend_income", "received_allowances_dividend_income",
      "national_insurance", "uc_income_tax_on_earnings", "uc_income_tax_on_trade"]
HV = ["household_tax", "household_benefits", "household_net_income", "hbai_household_net_income"]
BV = ["universal_credit", "pension_credit", "working_tax_credit", "child_tax_credit", "housing_benefit", "child_benefit",
      "council_tax_benefit", "council_tax_reduction", "winter_fuel_allowance", "income_support", "winter_fuel_payment"]
ALL = PV + BV + HV

def setup():
    T.mkdir(exist_ok=True); m = T / "main"
    if not m.exists():
        subprocess.run(["git", "-C", str(ROOT), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", MAIN], check=True)
        subprocess.run(["git", "-C", str(ROOT), "worktree", "add", "-q", "--detach", str(m), MAIN], check=True)

def work(side, tag, jobs, limit=900):
    a, b = T / f"{side}{tag}.in", T / f"{side}{tag}.out"; pickle.dump(jobs, open(a, "wb"))
    root = ROOT if side == "head" else T / "main"
    env = dict(os.environ, PYTHONPATH=str(root), PYTHONSAFEPATH="1")
    try: p = subprocess.run([sys.executable, str(W), str(a), str(b)], env=env, cwd=str(root), capture_output=True, text=True, timeout=limit); err = p.stderr[-400:]
    except subprocess.TimeoutExpired: err = "TIMEOUT"
    if not b.exists(): return {"file": "none", "jobs": [], "err": err}
    o = pickle.load(open(b, "rb")); assert Path(o["file"]).is_relative_to(root), o["file"]; o["err"] = err; return o

NAT = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_WEST"]
def draw(year, n, dividends=True):
    r = np.random.default_rng(59000 + year); homes = []
    amt = lambda hi, p=1.0: round(float(r.uniform(0, hi)), 2) if r.random() < p else 0.0
    PA = 10600 if year == 2015 else 11000 if year == 2016 else 11500 if year == 2017 else 11850 if year == 2018 else 12500 if year < 2021 else 12570
    def adult(kind):
        f = {"age": int(r.integers(25, 60))}
        if kind == "pen":
            f["age"] = int(r.integers(70, 85)); f["state_pension"] = amt(12000); f["private_pension_income"] = amt(14000, .7)
        elif kind == "trade":
            f["self_employment_income"] = amt(20000)
            if r.random() < .3: f["self_employment_income"] = 0.0; f["trading_loss"] = amt(8000); f["employment_income"] = amt(20000)
        else:
            f["employment_income"] = float(PA + r.choice([0, 1, 1000, 1260, 2000, 5000])) if r.random() < .3 else amt(float(r.choice([14000, 25000, 60000])), .9)
        if r.random() < .3: f["savings_interest_income"] = amt(9000)
        if dividends and r.random() < .3: f["dividend_income"] = amt(12000)
        if r.random() < .25: f["capital_gains_before_response"] = amt(25000)
        if r.random() < .25: f["personal_pension_contributions"] = amt(5000)
        if r.random() < .1: f["employee_pension_contributions"] = amt(2000)
        tot = sum(v for k, v in f.items() if k != "age")
        f["gift_aid"] = float(r.choice([0, 0, 0, .01, 1, round(tot * .1, 2), round(tot * .3, 2), round(tot * 1.5 + 100, 2), amt(9000), amt(2000), amt(500)]))
        f["would_claim_marriage_allowance"] = True
        return f
    for i in range(n):
        k = i % 6; kind = {0: "work", 1: "work", 2: "pen", 3: "trade", 4: "work", 5: "work"}[k]; bus = []
        cl = year < 2025 and r.random() < .4
        bf = lambda m: {"is_married": m, "would_claim_uc": not cl, "would_claim_WTC": cl, "would_claim_CTC": cl, "would_claim_housing_benefit": cl or kind == "pen", "would_claim_pc": True, "would_claim_council_tax_reduction": True, "would_claim_child_benefit": True}
        two = k in (0, 2, 4) or r.random() < .3
        ppl = [adult(kind)] + ([adult(kind if r.random() < .8 else "work")] if two else [])
        if r.random() < .3 and kind != "pen":
            o = ppl[0]; x = amt(9000) + 1000; o["property_income"] = x; o["property_rental_income"] = x
            if r.random() < .8: o["property_finance_costs"] = amt(6000)
        kids = [] if kind == "pen" else [{"age": int(r.integers(1, 15))} for _ in range(int(r.choice([0, 0, 1, 2])))]
        bus.append({"people": ppl + kids, "facts": bf(two and (kind == "pen" or r.random() < .85))})
        if k == 4:
            c = adult("work"); c["age"] = 24; bus.append({"people": [c], "facts": bf(False)})
        homes.append({"bus": bus, "facts": {"region": str(r.choice(NAT)), "council_tax": float(r.integers(800, 2200)), "rent": float(r.choice([0, 6000, 9000])), "tenure_type": "RENT_PRIVATELY"}})
    return homes

def index(homes):
    hid, bid, slot, facts, married = [], [], [], [], []; b0 = 0
    for h, home in enumerate(homes):
        for bu in home["bus"]:
            for j, f in enumerate(bu["people"]):
                hid.append(h); bid.append(b0); slot.append(j if f["age"] >= 18 else 9); facts.append(f)
                married.append(bool(bu["facts"].get("is_married")) and len([x for x in bu["people"] if x["age"] >= 18]) == 2)
            b0 += 1
    return np.array(hid), np.array(bid), np.array(slot), facts, np.array(married)

def year_job(year):
    homes = draw(year, N); hid, bid, slot, facts, married = index(homes); tag = str(year)
    get = lambda k: np.array([float(f.get(k, 0) or 0) for f in facts])
    h = work("head", tag, [dict(name="head", year=year, homes=homes, vars=ALL, reform=REF)])
    if not h["jobs"] or "v" not in h["jobs"][0] or "error" in h["jobs"][0]: return year, None, h["err"] + str(h["jobs"][:1])[:600]
    H = h["jobs"][0]["v"]; jobs = [dict(name="main", year=year, homes=homes, vars=ALL, reform=REF)]
    fin = (get("property_finance_costs") > 0)
    force_h = {"makes_marriage_allowance_election": H["makes_marriage_allowance_election"] > 0, "uses_property_allowance": H["uses_property_allowance"] > 0}
    jobs.append(dict(name="as_head", year=year, homes=homes, vars=ALL, force=force_h, reform=REF))
    for e in range(3):
        for rt in range(2):
            el = married & (slot == e - 1); ro = np.where(fin, bool(rt), H["uses_property_allowance"] > 0)
            f = {"makes_marriage_allowance_election": el, "uses_property_allowance": ro}
            jobs.append(dict(name=f"c{e}{rt}", year=year, homes=homes, vars=PV, force=f, reform=REF))
            jobs.append(dict(name=f"t{e}{rt}", year=year, homes=homes, vars=PV, force=f, reform=REF, zero=("personal_pension_contributions",)))
    m = work("main", tag, jobs)
    bad = [j["error"] for j in m["jobs"] if "error" in j]
    if bad or len(m["jobs"]) < len(jobs): return year, None, f"{len(m['jobs'])} jobs; {m['err']} {bad[:1]}"[:700]
    return year, dict(homes=homes, H=H, M={j["name"]: j["v"] for j in m["jobs"]}, th=h["jobs"][0]["t"], tm=m["jobs"][0]["t"]), ""

N = 66; REF = None; AF = .25
YEARS = list(range(2015, 2031))

def test_compare():
    setup(); t0 = time.time(); L = []; tot = {}
    with ThreadPoolExecutor(4) as ex: res = list(ex.map(year_job, YEARS))
    rows = []; add = lambda k, v=1: tot.__setitem__(k, tot.get(k, 0) + v)
    ext = {}
    def lo(k, a):
        if len(a): c = ext.setdefault(k, [0., 0., 0]); c[0] = max(c[0], a.max()); c[1] = min(c[1], a.min()); c[2] += int((abs(a) > .005).sum())
    for year, d, err in res:
        if d is None: L.append(f"{year} ERROR {err}"); continue
        homes, H, M = d["homes"], d["H"], d["M"]; hid, bid, slot, facts, married = index(homes); n = len(hid); m0 = M["main"]
        g = np.array([float(f.get("gift_aid", 0)) for f in facts]); nb = bid.max() + 1; bs = lambda a: np.bincount(bid, a, nb)
        hg = np.bincount(hid, g, len(homes)) > 0; phg = hg[hid]
        size = {n: phg, len(homes): hg}
        bg = np.bincount(bid, g, nb) > 0; bh = np.zeros(nb, int); bh[bid] = hid
        nodiff = 0
        for v in m0:
            a, b = H[v], m0[v]; own = phg if v in PV else hg if v in HV else hg[bh] if len(a) == nb else phg if len(a) == n else None
            if own is None: L.append(f"{year} {v} size {len(a)}"); continue
            x = a[~own] != b[~own]
            if x.any(): nodiff += int(x.sum()); L.append(f"{year} NON-DONOR HOME MOVES {v}: {np.abs(a[~own]-b[~own]).max()}")
            if v not in ("allowances",): lo(v, a - b)
        # law
        A = AF * np.maximum(0, g); ras = np.array([float(f.get("personal_pension_contributions", 0)) for f in facts])
        best = np.full(nb, np.inf); law = np.zeros(n)
        for e in range(3):
            for rt in range(2):
                c, t = M[f"c{e}{rt}"], M[f"t{e}{rt}"]
                red = t["capped_mcad"] + t["marriage_allowance_tax_reduction"] + t["property_finance_cost_relief"]
                t5 = t["income_tax_pre_charges"] - red
                if year == 2015: t5 = t5 + .1 * np.maximum(0, t["taxable_dividend_income"] - t["received_allowances_dividend_income"])
                ch = np.maximum(0, A - np.maximum(0, t5) - np.maximum(0, c["capital_gains_tax"]))
                x = c["income_tax_before_winter_fuel_payment_charge"] + ch
                s = bs(x); ok = np.ones(nb, bool)
                if e:
                    el = married & (slot == e - 1); re = married & (slot == 2 - e)
                    q = c["meets_marriage_allowance_income_conditions"] > 0
                    ok = (bs(el & q & (c["personal_allowance"] > 0)) > 0) & (bs(re & q & (c["marriage_allowance_tax_reduction"] > 0)) > 0) & (bs(c["married_couples_allowance"] > 0) == 0)
                better = ok & (s < best - .006); best = np.where(better, s, best); law = np.where(better[bid], x, law)
        hT = H["income_tax_before_winter_fuel_payment_charge"] + H["gift_aid_charge"]; mT = m0["income_tax_before_winter_fuel_payment_charge"]
        dh, dm = bs(hT) - best, bs(mT) - best; ani = bs(H["adjusted_net_income"] > 99000) > 0
        far = np.abs(dh) > np.abs(dm) + .02; off = np.abs(dh) > .02
        add("units", nb); add("people", n); add("donors", int((g > 0).sum())); add("RAS donors", int(((g > 0) & (ras > 0)).sum())); add("units further than main (couple's tax)", int(far.sum())); add("units off my sum", int(off.sum())); add("units main off", int((np.abs(dm) > .02).sum()))
        for b in np.where(far | (off & ~ani))[0][:3]:
            L.append(f"{year} unit {b} head-law {dh[b]:.2f} main-law {dm[b]:.2f} {homes[bh[b]]['facts']['region']} " + str([{k: v for k, v in facts[i].items() if v and k != 'would_claim_marriage_allowance'} for i in np.where(bid == b)[0]])[:330])
        # person: law under the head's own choices; benefits as main gives them with the head's choices
        F = M["as_head"]
        for v in BV + ["household_benefits", "household_net_income"]:
            if v not in H: L.append(f"{year} no {v}"); continue
            a = H[v] - F[v]
            if v == "household_net_income": a = a + np.bincount(hid, H["gift_aid_charge"], len(homes))
            if (np.abs(a) > .02).any(): i = int(np.abs(a).argmax()); L.append(f"{year} {v} differs from main with the same elections: {int((np.abs(a)>.02).sum())}, {a[i]:.2f} at {i}")
        el0, el1 = m0["makes_marriage_allowance_election"] > 0, H["makes_marriage_allowance_election"] > 0
        add("new elections", int((el1 & ~el0).sum())); add("withdrawn", int((el0 & ~el1).sum())); add("route moved", int((H["uses_property_allowance"] != m0["uses_property_allowance"]).sum()))
        fall = H["income_tax"] - m0["income_tax"] < -.005; moved = np.bincount(bid, el0 != el1, nb)[bid] > 0; add("tax falls", int(fall.sum())); add("tax falls without election change", int((fall & ~moved).sum()))
        add("nondonor values moved", nodiff); L.append(f"{year}: head {d['th']:.0f}s main {d['tm']:.0f}s charge max {H['gift_aid_charge'].max():.2f} n={int((H['gift_aid_charge']>0).sum())} UC>0 {int((H['universal_credit']>0).sum())} PC>0 {int((H['pension_credit']>0).sum())} TC>0 {int((H['working_tax_credit']+H['child_tax_credit']>0).sum())} CTR>0 {int((H['council_tax_benefit']>0).sum())}")
    L.append(str(tot)); L.append("extremes head-main [max,min,count]: " + "; ".join(f"{k} {v[0]:.2f}/{v[1]:.2f}/{v[2]}" for k, v in ext.items() if v[2])[:390]); L.append(f"{time.time()-t0:.0f}s")
    pytest.fail("\n".join(x[:395] for x in L[-84:]), pytrace=False)
