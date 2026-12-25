"""Throwaway comparison of two commits on made-up homes. Not for merging."""

import os
import pickle
import subprocess
import sys
import time
import traceback
import warnings
from decimal import ROUND_CEILING, Decimal as D

MAIN = "df7b86a87aa5a6c5848e5464753f21a9076cd83e"
SMP, SPP = "statutory_maternity_pay", "statutory_paternity_pay"
FLAT = {2015: "139.58", 2016: "139.58", 2017: "140.98", 2018: "145.18",
        2019: "148.68", 2020: "151.20", 2021: "151.97", 2022: "156.66",
        2023: "172.48", 2024: "184.03", 2025: "187.18", 2026: "194.32"}
LEL = {2015: 112, 2016: 112, 2017: 113, 2018: 116, 2019: 118, 2020: 120,
       2021: 120, 2022: 123, 2023: 123, 2024: 123, 2025: 125, 2026: 129}
KEYS = """household_net_income hbai_household_net_income income_tax
national_insurance ni_class_1_employee ni_employer universal_credit
housing_benefit council_tax_reduction pension_credit child_benefit
working_tax_credit child_tax_credit tax_credits_statutory_parental_pay
tax_credits_current_year_income income_support esa_income jsa_income
gov_balance gov_tax gov_spending household_benefits employment_benefits
adjusted_net_income benefit_cap_reduction scottish_child_payment
marriage_allowance uc_earned_income uc_childcare_element employer_cost
pre_budget_change_household_benefits household_tax tax_free_childcare""".split()


def up(x):
    return (x * 100).to_integral_value(ROUND_CEILING) / 100


def pay(rate, days):
    return (days // 7) * up(rate) + up(rate * (days % 7) / 7)


def smp(earn, d1, d2, year, qy, cont):
    e = D(str(earn))
    if not cont or e < LEL[qy or year]:
        return 0.0
    r = e * D("0.9")
    return float(pay(r, min(max(d1, 0), 42))
                 + pay(min(r, D(FLAT[year])), min(max(d2, 0), 231)))


def spp(earn, d, year, qy, cont):
    e = D(str(earn))
    if not cont or e < LEL[qy or year]:
        return 0.0
    return float(pay(min(e * D("0.9"), D(FLAT[year])), min(max(d, 0), 14)))


def draw(rng, year, n, kind):
    """kind: 'none' (no facts), 'facts' or 'typed' from the same draws."""
    people, bus, hhs = {}, {}, {}
    for h in range(n):
        region = str(rng.choice(["LONDON", "NORTH_EAST", "SCOTLAND", "WALES",
                                 "NORTHERN_IRELAND"]))
        rent = float(rng.choice([0, 4000, 9000, 14000]))
        hh = {"members": [], "region": {year: region}, "rent": {year: rent},
              "tenure_type": {year: "RENT_FROM_COUNCIL" if rent and h % 2 else
                              "RENT_PRIVATELY" if rent else "OWNED_OUTRIGHT"},
              "council_tax": {year: float(rng.choice([0, 1200, 2100]))}}
        for b in range(int(rng.choice([1, 1, 1, 2]))):
            names = []
            adults = int(rng.choice([1, 2]))
            for a in range(adults):
                nm = f"p{h}_{b}_{a}"
                old = rng.random() < 0.12
                p = {"age": int(rng.integers(66, 85)) if old else int(rng.integers(17, 60)),
                     "gender": "FEMALE" if a == 0 else "MALE",
                     "employment_income": float(rng.choice([0, 0, 3000, 6240, 12570, 15000, 24000, 52000, 105000])),
                     "hours_worked": float(rng.choice([0, 832, 1560, 1950])),
                     "self_employment_income": float(rng.choice([0, 0, 0, 0, 5000, -2000, 20000])),
                     "savings_interest_income": float(rng.choice([0, 0, 0, 400, 3000])),
                     "statutory_sick_pay": float(rng.choice([0, 0, 0, 0, 900])),
                     "employee_pension_contributions": float(rng.choice([0, 0, 600])),
                     "private_pension_income": 7000.0 if old else 0.0,
                     "is_disabled_for_benefits": bool(rng.random() < 0.1),
                     "childcare_expenses": 0.0}
                x = rng.random()
                w1, w2, w3 = int(rng.choice([0, 7, 21, 42, 45, 63])), int(rng.choice([-7, 0, 3, 70, 91, 231, 300])), int(rng.choice([0, 7, 10, 14, 30]))
                lim = LEL[min(year, 2026)]
                e = float(rng.choice([0, -50, lim, lim - 0.01, lim + 0.01, 200.01, 215.91, 333.33, 500, 1234.56]))
                qy = int(rng.choice([0, 0, 0, year, max(2015, year - 1)]))
                cont = bool(rng.random() < 0.85)
                amt = float(rng.choice([450, 2000.5, 8772.99, 5265]))
                gw = float(rng.choice([-1, 2, 20, 39]))
                pre, q = (SMP, smp) if a == 0 else (SPP, spp)
                if kind == "none":
                    if x < 0.4:
                        p[pre] = amt if a == 0 else amt / 20
                        if x < 0.2:
                            p[pre + "_weeks"] = gw if a == 0 else min(gw, 2)
                elif x < 0.75:
                    typed = x < 0.1
                    if a == 0:
                        val = smp(e, w1, w2, year, qy, cont)
                        wk = (min(max(w1, 0), 42) + min(max(w2, 0), 231)) / 7
                    else:
                        val = spp(e, w3, year, qy, cont)
                        wk = min(max(w3, 0), 14) / 7
                    if kind == "facts":
                        p[pre + "_average_weekly_earnings"] = e
                        p[pre + "_continuous_employment"] = cont
                        p[pre + "_qualifying_year"] = qy
                        if a == 0:
                            p[pre + "_earnings_related_weeks"] = w1 / 7
                            p[pre + "_later_weeks"] = w2 / 7
                        else:
                            p[pre + "_paid_weeks"] = w3 / 7
                        if typed:
                            p[pre] = amt
                            p[pre + "_weeks"] = max(gw, 0)
                    else:
                        p[pre] = amt if typed else val
                        p[pre + "_weeks"] = max(gw, 0) if typed else wk
                p["own"] = 1  # dropped below
                people[nm] = {k: {year: v} for k, v in p.items() if k != "own"}
                names.append(nm)
            for c in range(int(rng.choice([0, 1, 1, 2, 3]))):
                nm = f"p{h}_{b}_c{c}"
                people[nm] = {"age": {year: int(rng.integers(0, 16))},
                              "childcare_expenses": {year: float(rng.choice([0, 0, 3000]))}}
                names.append(nm)
            bu = {"members": names}
            legacy = rng.random() < 0.45
            if VARS and "claims_legacy_benefits" in VARS:
                bu["claims_legacy_benefits"] = {year: bool(legacy)}
            for w in ("would_claim_uc", "would_claim_CTC", "would_claim_WTC",
                      "would_claim_IS", "would_claim_housing_benefit",
                      "would_claim_child_benefit", "would_claim_council_tax_reduction"):
                if w in VARS and VARS[w].entity.key == "benunit":
                    bu[w] = {year: True}
            bus[f"b{h}_{b}"] = bu
            hh["members"] += names
        hhs[f"h{h}"] = hh
    return {"people": people, "benunits": bus, "households": hhs}


VARS = {}


def worker(side, job, out):
    global VARS
    import numpy as np
    import policyengine_uk
    from policyengine_uk import Simulation
    from policyengine_uk.system import system
    from policyengine_uk.utils.scenario import Scenario
    warnings.simplefilter("ignore")
    VARS = system.variables
    path = policyengine_uk.__file__
    assert ("/tmp/zzmain" in path) == (side == "main"), path
    kind, year = job.rsplit(":", 1)
    year = int(year)
    res = {"n": 0, "err": {}, "path": path}
    t0 = time.time()

    def run(tag, sim, y, names):
        for v in names:
            if time.time() - t0 > 480:
                res["err"]["TIME " + tag] = v
                break
            try:
                a = np.asarray(sim.calculate(v, y))
                res[tag, v] = a.astype(str) if a.dtype.kind in "OSU" else a.astype(float)
            except Exception as ex:
                res["err"][tag + " " + v] = repr(ex)[:150]
        res["n"] += 1

    def everything():
        return [v for v, x in VARS.items()
                if x.definition_period == "year" and SMP not in v and SPP not in v]

    seed = year * 7 + len(kind)
    names = [k for k in KEYS if k in VARS]
    if kind == "none":
        s = Simulation(situation=draw(np.random.default_rng(seed), year, 60, "none"))
        run("none", s, year, everything() if year in (2016, 2021, 2024, 2026) else names)
        for y in (year + 1, year + 3):
            run(f"none next{y-year}", s, y, names)
    else:
        k = "facts" if side == "branch" else "typed"
        sit = draw(np.random.default_rng(seed), year, 150 if year not in (2017, 2023, 2025) else 60, k)
        s = Simulation(situation=sit)
        if side == "branch":
            for pre in (SMP, SPP):
                res["got", pre] = np.asarray(s.calculate(pre + "_received", year), float)
        else:
            for pre in (SMP, SPP):
                res["got", pre] = np.asarray(s.calculate(pre, year), float)
        run("facts", s, year, everything() if year in (2017, 2023, 2025) else names)
        if side == "branch":
            sc = Scenario(parameter_changes={"gov.hmrc.income_tax.allowances.personal_allowance.amount": {str(year): 5000}})
        else:
            sc = Scenario(parameter_changes={"gov.hmrc.income_tax.allowances.personal_allowance.amount": {str(year): 5000}})
        run("reform", Simulation(situation=sit, scenario=sc), year, names)
        if side == "branch":
            # Export, reload, and the years after.
            from policyengine_uk.data import UKSingleYearDataset
            for label in ("export", "frame"):
                try:
                    if label == "export":
                        ds = UKSingleYearDataset.from_simulation(s, year)
                        res["cols"] = [c for c in ds.person.columns if "statutory" in c]
                    else:
                        ds = s.to_input_dataframe()
                    r = Simulation(dataset=ds)
                    for v in (SMP + "_received", SPP + "_received", "household_net_income"):
                        for y in (year, year + 1):
                            a, b = np.asarray(s.calculate(v, y), float), np.asarray(r.calculate(v, y), float)
                            if v == "household_net_income" and y > year:
                                continue
                            res["trip", label, v, y - year] = (float(np.abs(a - b).max()), float(a.sum()), float(b.sum()))
                except Exception:
                    res["err"]["trip " + label] = traceback.format_exc()[-300:]
    with open(out, "wb") as f:
        pickle.dump(res, f)


def test_compare(tmp_path):
    import numpy as np
    import pytest
    sh = lambda *c, **k: subprocess.run(c, capture_output=True, text=True, **k)
    root = os.getcwd()
    log = []
    r = sh("git", "fetch", "--depth", "1", "origin", MAIN)
    r2 = sh("git", "worktree", "add", "--detach", "/tmp/zzmain", MAIN)
    log.append((r.returncode, r2.returncode, r2.stderr[-200:] if r2.returncode else ""))
    jobs = [f"facts:{y}" for y in (2017, 2023, 2025, 2015, 2016, 2018, 2019, 2020, 2021, 2022, 2024, 2026)]
    jobs += [f"none:{y}" for y in (2016, 2021, 2024, 2026, 2015, 2018, 2023, 2025, 2028)]
    todo = [(j, s) for j in jobs for s in ("main", "branch")]
    t0, running, done, bad = time.time(), [], {}, []
    while todo or running:
        while todo and len(running) < 4 and time.time() - t0 < 900:
            j, s = todo.pop(0)
            o = str(tmp_path / f"{j}-{s}.pkl".replace(":", "_"))
            e = dict(os.environ, PYTHONPATH="/tmp/zzmain" if s == "main" else root)
            p = subprocess.Popen([sys.executable, __file__, s, j, o], env=e, cwd="/tmp",
                                 stdout=subprocess.DEVNULL, stderr=open(o + ".err", "w"))
            running.append((p, j, s, o))
        if todo and time.time() - t0 >= 900:
            bad.append("not started " + ",".join(f"{j}-{s}" for j, s in todo)); todo = []
        time.sleep(1)
        for x in list(running):
            if x[0].poll() is not None:
                running.remove(x)
                if os.path.exists(x[3]):
                    done[x[1], x[2]] = pickle.load(open(x[3], "rb"))
                else:
                    bad.append(f"{x[1]}-{x[2]}: " + open(x[3] + ".err").read()[-250:].replace("\n", " | "))
    out = [f"setup {log} secs {time.time()-t0:.0f}"] + bad
    for j in jobs:
        if (j, "main") not in done or (j, "branch") not in done:
            continue
        m, b = done[j, "main"], done[j, "branch"]
        same = diff = 0
        moved = []
        for k in m:
            if not isinstance(k, tuple) or k[0] == "got":
                continue
            if k not in b:
                moved.append(f"{k[0]}.{k[1]} missing"); continue
            x, y = m[k], b[k]
            if x.dtype.kind in "US":
                d = (x != y).sum(); worst = 0
            else:
                gap = np.abs(np.nan_to_num(x) - np.nan_to_num(y)); d = (gap > 0.02).sum(); worst = gap.max()
            same += d == 0; diff += d > 0
            if d:
                moved.append(f"{k[0]}.{k[1]} n={d} max={worst:.2f}")
        paid = ""
        if j.startswith("facts"):
            for pre in (SMP, SPP):
                g = np.abs(m["got", pre] - b["got", pre]); paid += f" {pre[10:13]} paid={int((m['got', pre] > 0).sum())}/{len(g)} maxgap={g.max():.4f}"
        errs = {e for e in b["err"] if e not in m["err"]}
        errm = {e for e in m["err"] if e not in b["err"]}
        out.append(f"{j}: same={same} moved={diff}{paid} err m={len(m['err'])} b={len(b['err'])} newerr={sorted(errs)[:3]} gone={sorted(errm)[:3]}")
        out += ["   " + "; ".join(moved[:14])] if moved else []
        if b["err"]:
            out.append("   berr " + str(list(b["err"].items())[:2])[:300])
        t = {k[1:]: v for k, v in b.items() if isinstance(k, tuple) and k[0] == "trip"}
        w = {k: v for k, v in t.items() if v[0] > 0.02}
        if t:
            out.append(f"   trips ok {len(t)-len(w)} off {str(w)[:300]} {b.get('cols')}"[:380])
    pytest.fail("\n".join(out))


if __name__ == "__main__":
    sys.path = [p for p in sys.path if not p.endswith("policyengine_uk/tests")]
    worker(*sys.argv[1:])
