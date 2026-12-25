"""Throwaway comparison of two commits on made-up homes. Not for merging."""

import os
import pickle
import subprocess
import sys
import tempfile
import time
import traceback
import warnings

MAIN = "df7b86a87aa5a6c5848e5464753f21a9076cd83e"
W, SW, REP = ("jsa_contrib_assessed_payable_weeks", "jsa_contrib_use_assessed_award",
              "jsa_contrib_reported")
FACTS = {SW: True, "jsa_contrib_assessed_conditions_met": True, "would_claim_jsa_contrib": True}


def worker(side, job, out):
    import numpy as np
    import pandas as pd
    import policyengine_uk
    from policyengine_uk import Simulation, parameters
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import apply_uprating, extend_single_year_dataset
    from policyengine_uk.system import system
    from policyengine_uk.utils.scenario import Scenario
    from policyengine_uk.scenarios import no_economic_assumptions
    warnings.simplefilter("ignore")
    assert ("/tmp/zzmain" in policyengine_uk.__file__) == (side == "main")
    res = {}
    tmp = tempfile.mkdtemp()

    def frame(year, n=1, **cols):
        ids = np.arange(1, n + 1)
        return UKSingleYearDataset(
            person=pd.DataFrame({"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": 45, **cols}),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame({"household_id": ids, "household_weight": 1.0, "region": "LONDON",
                                    "tenure_type": "OWNED_OUTRIGHT", "rent": 0.0, "council_tax": 0.0}),
            fiscal_year=year)

    def vals(sim, years, v="jsa_contrib"):
        return [np.round(np.asarray(sim.calculate(v, y), float), 2).tolist() for y in years]

    def do(tag, fn):
        try:
            res[tag] = fn()
        except Exception as ex:
            res[tag] = "ERR " + repr(ex)[:160] + traceback.format_exc()[-160:].replace("\n", "|")

    def resave(ds, name):
        p = os.path.join(tmp, name + ".h5")
        ds.save(p)
        return type(ds)(p)

    def jcols(ds, years):
        return [sorted(c for c in ds[y].person.columns if "jsa" in c and ("age" in c or c in (W, REP))) for y in years]

    def situ(people):
        names = list(people)
        return {"people": people, "benunits": {"b" + n: {"members": [n]} for n in names},
                "households": {"h": {"members": names}}}

    if job == "routes":
        one = lambda w: {"age": {2025: 45}, W: w, **{k: {2025: True} for k in FACTS}}
        sim = lambda: Simulation(situation=situ({"a": one({2025: 26})}))
        sims = sim
        do("01 situation 26 weeks 2025: 25,26,27", lambda: vals(sim(), (2025, 2026, 2027)))

        sim = lambda: Simulation(dataset=frame(2025, **FACTS, **{W: 26}))

        def export(y):
            s = sim(); first = vals(s, [y])[0] + vals(s, [y], "household_net_income")[0]
            ds = UKSingleYearDataset.from_simulation(s, y)
            r = Simulation(dataset=ds)
            r2 = Simulation(dataset=resave(ds, f"x{y}"))
            return {"before": first, "after": vals(r, [y])[0] + vals(r, [y], "household_net_income")[0],
                    "file": vals(r2, [y])[0], "weeks": ds.person[W].tolist()}
        do("02 export 2025 and reload", lambda: export(2025))
        do("03 export 2026 and reload", lambda: export(2026))
        do("04 export 2027 and reload", lambda: export(2027))
        do("05 input dataframe trip 25-27", lambda: vals(Simulation(dataset=sim().to_input_dataframe()), (2025, 2026, 2027)))
        ext = lambda: extend_single_year_dataset(frame(2025, **FACTS, **{W: 26, REP: 600.0}), parameters, end_year=2028)
        do("06 extended 25-28", lambda: vals(Simulation(dataset=ext()), range(2025, 2029)))
        do("07 extended saved, reloaded 25-28", lambda: vals(Simulation(dataset=resave(ext(), "e")), range(2025, 2029)))
        do("08 extended columns 25-27", lambda: jcols(ext(), (2025, 2026, 2027)))

        def trip_ds(end):
            s = Simulation(dataset=ext())
            ds = UKSingleYearDataset.from_simulation(s, end)
            return vals(s, [end]) + vals(Simulation(dataset=ds), [end])
        do("09 dataset sim, export 2026: before, after", lambda: trip_ds(2026))

        def two(a1, a2, w1=13, w2=10, reset=True):
            ds = UKMultiYearDataset(datasets=[frame(2025, **{**FACTS, W: w1, "age": a1}), frame(2026, **{**FACTS, W: w2, "age": a2})])
            if reset:
                ds.reset_uprating(); ds = apply_uprating(ds, parameters)
            return ds
        do("10 24 then 25, direct", lambda: vals(Simulation(dataset=two(24, 25, reset=False)), (2025, 2026)))
        do("11 24 then 25, reset", lambda: vals(Simulation(dataset=two(24, 25)), (2025, 2026)))
        do("12 same, saved and reloaded", lambda: vals(Simulation(dataset=resave(two(24, 25), "t")), (2025, 2026)))
        do("13 columns after reset, save, reload", lambda: jcols(resave(two(24, 25), "t2"), (2025, 2026)))

        def fix_age(again, through):
            # 2026's age was typed as 24 by mistake. After the reset it is put right.
            ds = two(24, 24)
            if through:
                ds = resave(ds, "fa")
            ds[2026].person["age"] = 26
            if again:
                ds[2025].person["age"] = 26
                ds.reset_uprating(); ds = apply_uprating(ds, parameters)
            s = Simulation(dataset=ds)
            return vals(s, [2026]) + vals(s, [2026], "age")
        do("14 age corrected to 26 after reset: jsa 2026, age", lambda: fix_age(False, False))
        do("15 same through a file", lambda: fix_age(False, True))
        do("16 age corrected in both years, reset again", lambda: fix_age(True, False))
        do("17 same through a file", lambda: fix_age(True, True))

        def exp_reset():
            s = Simulation(dataset=two(24, 25))
            ds = UKSingleYearDataset.from_simulation(s, 2026)
            return [vals(s, [2026]), vals(Simulation(dataset=ds), [2026, 2027]), jcols({0: ds}, [0])]
        do("18 reset sim exported at 2026", exp_reset)

        def core(first, later, years=(2025, 2026, 2027), save=False, v="jsa_contrib", edit=None):
            import h5py
            p = os.path.join(tmp, f"c{time.time_ns()}.h5")
            with h5py.File(p, "w") as f:
                for name, x in first.load().items():
                    if x.dtype.kind in "OU":
                        x = system.variables[name].possible_values.encode(np.asarray(x))
                    f.create_dataset(f"{name}/{first.time_period}", data=x)
                for (name, y), x in later.items():
                    f.create_dataset(f"{name}/{y}", data=x)
            s = Simulation(dataset=p)
            if edit:
                edit(s.dataset); return vals(Simulation(dataset=s.dataset), years, v)
            if save:
                return [jcols(s.dataset, (2025, 2026)), vals(Simulation(dataset=resave(s.dataset, "cc")), years, v)]
            return vals(s, years, v)
        base = lambda: frame(2025, **{**FACTS, W: 13, "age": 24})
        lat = {("age", 2026): [25], (W, 2026): [10]}
        do("19 core file 24 then 25", lambda: core(base(), lat))
        do("20 its dataset saved: columns, reloaded", lambda: core(base(), lat, save=True))

        def put26(d):
            d[2026].person["age"] = 26
        do("21 core file ages 24,24; 2026 age corrected to 26", lambda: core(base(), {("age", 2026): [24], (W, 2026): [10]}, edit=put26))
        tax = lambda: frame(2025, 2, employment_income=[20000.0, 30000.0], employment_income_tax_paid=[1000.0, 2000.0])
        do("22 core payroll reports kept, shuffled", lambda: core(tax(), {("person_id", 2026): [2, 1], ("employment_income_tax_paid", 2026): [2500.0, 1500.0], ("employment_income_tax_paid", 2041): [7.0, 9.0]}, (2025, 2026, 2027, 2041), v="employment_income_tax_paid"))
        do("23 two people, weeks 26/0 in 2025 and 0/10 in 2026", lambda: vals(Simulation(situation=situ({"a": one({2025: 26, 2026: 0}), "b": one({2025: 0, 2026: 10})})), (2025, 2026, 2027)))
        do("24 b has 2026 weeks, a has no 2026 entry", lambda: vals(Simulation(situation=situ({"a": one({2025: 26}), "b": one({2026: 10})})), (2025, 2026, 2027)))

        def later_set():
            s = sims(); s.set_input(W, 2026, np.array([5.0])); return vals(s, (2025, 2026, 2027))
        do("25 set_input 5 weeks for 2026", later_set)
        do("26 clone and branch", lambda: [vals(sims().clone(), (2025, 2026)), vals(sims().get_branch("x"), (2025, 2026))])
        do("27 same facts, reform to rate", lambda: vals(Simulation(situation=situ({"a": one({2025: 10})}), scenario=Scenario(parameter_changes={"gov.dwp.JSA.contrib.amount_over_25": {"2025": 100}})), (2025, 2026)))
        do("28 month entry", lambda: vals(Simulation(situation=situ({"a": one({2025: 10, 2026: 182 / 7})})), (2025, 2026)))

    if job == "reports":
        rng = np.random.default_rng(5)
        n = 60
        rep = np.round(rng.choice([0, 100.01, 600, 955.5, 1333.33, 4784], n), 2)
        inc = rng.choice([0.0, 9000.0, 25000.0], n)
        mk = {"none": lambda: frame(2024, n, **{REP: rep, "employment_income": inc}),
              "off": lambda: frame(2024, n, **{REP: rep, SW: False, "employment_income": inc}),
              "mixed": lambda: frame(2024, n, **{REP: rep, SW: np.arange(n) % 4 == 0, "employment_income": inc})}
        cpi = "gov.economic_assumptions.yoy_growth.obr.consumer_price_index"
        sc = {"plain": {}, "flat": {"scenario": no_economic_assumptions},
              "growth": {"scenario": Scenario(parameter_changes={cpi: {"2026": 0.5, "2027": 0.5}})}}
        for m, f in mk.items():
            for k, a in sc.items():
                def go(f=f, a=a):
                    s = Simulation(dataset=f(), **a)
                    return [np.asarray(s.calculate(v, y), float) for v in ("jsa_contrib", REP, "household_net_income", "income_tax") for y in (2024, 2025, 2027, 2030)]
                do(f"{m} {k}", go)
            do(f"{m} dataset column 2027", lambda f=f: [REP in Simulation(dataset=f()).dataset[2027].person])
            do(f"{m} export 2027 reload", lambda f=f: [np.asarray(Simulation(dataset=UKSingleYearDataset.from_simulation(Simulation(dataset=f()), 2027)).calculate(v, y), float) for v in (REP, "household_net_income") for y in (2027, 2028)])

    if job.startswith("homes"):
        year = int(job[5:])
        rng = np.random.default_rng(year)
        people, bus, hhs = {}, {}, {}
        for h in range(120):
            names = []
            couple = h % 3 != 0
            for a in range(2 if couple else 1):
                nm = f"p{h}_{a}"
                old = a == 1 and h % 4 == 0
                wk = int(rng.choice([0, 5, 26, 30, -3])); e = float(rng.choice([0, 5, 20, 99.99, 200])); pn = float(rng.choice([0, 0, 50, 60.5]))
                age = int(rng.integers(67, 80)) if old else int(rng.choice([18, 24, 25, 40, 60]))
                use = bool(rng.random() < 0.5) and not old
                p = {"age": age, "employment_income": float(rng.choice([0, 0, 0, 3000, 16000])),
                     "esa_contrib_reported": float(rng.choice([0, 0, 0, 4000])),
                     "private_pension_income": 9000.0 if old else 0.0,
                     REP: 0.0 if use else float(rng.choice([0, 0, 1500]))}
                if use:
                    p.update({k: True for k in FACTS}); p[W] = wk
                    p["jsa_contrib_assessed_weekly_net_earnings"] = e; p["jsa_contrib_assessed_weekly_pension"] = pn
                people[nm] = {k: {year: v} for k, v in p.items()}
                names.append(nm)
            for c in range(int(rng.choice([0, 0, 1, 2]))):
                nm = f"p{h}_c{c}"; people[nm] = {"age": {year: int(rng.integers(1, 15))}}; names.append(nm)
            bus[f"b{h}"] = {"members": names, "claims_legacy_benefits": {year: h % 2 == 0},
                            "esa_income_reported": {year: 1000.0} if False else {}}
            del bus[f"b{h}"]["esa_income_reported"]
            hhs[f"h{h}"] = {"members": names, "region": {year: ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"][h % 4]}, "rent": {year: 6000.0 * (h % 3 > 0)}}
        sit = {"people": people, "benunits": bus, "households": hhs}
        s = Simulation(situation=sit)
        t0 = time.time()
        errs = 0
        for v, x in system.variables.items():
            if x.definition_period != "year" or v == "jsa_contrib_assessed_age" or time.time() - t0 > 400:
                continue
            try:
                a = np.asarray(s.calculate(v, year)); res["v " + v] = a.astype(str) if a.dtype.kind in "OSU" else a.astype(float)
            except Exception:
                errs += 1
        res["errs"] = [errs]
        for v in ("jsa_contrib", "household_net_income", "universal_credit", "esa_income"):
            res["next " + v] = np.asarray(s.calculate(v, year + 1), float)
    with open(out, "wb") as f:
        pickle.dump(res, f)


def test_compare(tmp_path):
    import numpy as np
    import pytest
    root = os.getcwd()
    for c in (["git", "fetch", "--depth", "1", "origin", MAIN], ["git", "worktree", "add", "--detach", "/tmp/zzmain", MAIN]):
        subprocess.run(c, capture_output=True)
    jobs = ["routes", "reports", "homes2016", "homes2024", "homes2025", "homes2026"]
    running, done, bad = [], {}, []
    for j in jobs:
        for s in ("main", "branch"):
            while sum(p[0].poll() is None for p in running) >= 4:
                time.sleep(1)
            o = str(tmp_path / f"{j}-{s}.pkl")
            e = dict(os.environ, PYTHONPATH="/tmp/zzmain" if s == "main" else root)
            running.append((subprocess.Popen([sys.executable, __file__, s, j, o], env=e, cwd="/tmp", stdout=subprocess.DEVNULL, stderr=open(o + ".err", "w")), j, s, o))
    for p, j, s, o in running:
        p.wait()
        if os.path.exists(o):
            done[j, s] = pickle.load(open(o, "rb"))
        else:
            bad.append(f"{j}-{s} " + open(o + ".err").read()[-300:].replace("\n", "|"))
    out = bad
    m, b = done.get(("routes", "main"), {}), done.get(("routes", "branch"), {})
    for k in sorted(set(m) | set(b)):
        out.append(f"{'==' if str(m.get(k)) == str(b.get(k)) else '!!'} {k}: M {m.get(k)} B {b.get(k)}".replace("jsa_contrib_", "")[:390])
    m, b = done.get(("reports", "main"), {}), done.get(("reports", "branch"), {})
    for k in m:
        x, y = m[k], b.get(k)
        if isinstance(x, str) or isinstance(y, str) or y is None or isinstance(x[0], bool):
            out.append(f"R {k}: M {str(x)[:170]} B {str(y)[:170]}")
        else:
            out.append(f"R {k}: gaps {[float(round(np.abs(p - q).max(), 3)) for p, q in zip(x, y)]}")
    for j in jobs[2:]:
        m, b = done.get((j, "main"), {}), done.get((j, "branch"), {})
        mv = []
        for k in m:
            if k not in b or k == "errs":
                continue
            x, y = m[k], b[k]
            d = (x != y).sum() if x.dtype.kind in "US" else (np.abs(np.nan_to_num(x) - np.nan_to_num(y)) > 0.005).sum()
            if d:
                mv.append(f"{k} n={d}")
        out.append(f"{j}: {len(m)} vars, errs {m.get('errs')} {b.get('errs')} missing {sorted(set(m) ^ set(b))[:4]} moved {mv[:12]}"[:390])
        if m:
            out.append(f"   assessed paid {int((m['v jsa_contrib_calculated'] > 0).sum())} next year main {int((m['next jsa_contrib'] > 0).sum())} branch {int((b['next jsa_contrib'] > 0).sum())}")
    pytest.fail("\n".join(out))


if __name__ == "__main__":
    sys.path = [p for p in sys.path if not p.endswith("policyengine_uk/tests")]
    worker(*sys.argv[1:])
