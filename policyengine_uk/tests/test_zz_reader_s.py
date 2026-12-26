"""Throwaway comparison for a review: not for merging."""

import fcntl
import os
import pickle
import random
import subprocess
import sys
import time

import numpy as np

MAIN = "3e1d734e204a40e327b9eda004c1a53c8058f0fa"
TA = "gov.hmrc.income_tax.allowances.trading_allowance"
PA = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
RUNS = [
    (2015, "zeros", None),
    (2015, "once", None),
    (2018, "zeros", None),
    (2018, "opening", None),
    (2021, "once", None),
    (2021, "none", None),
    (2024, "zeros", None),
    (2024, "once", None),
    (2024, "opening", None),
    (2025, "zeros", {TA: 3000, PA: 10000}),
    (2026, "zeros", None),
    (2026, "none", None),
    (2024, "sweep", None),
    (2026, "sweep", None),
]
REGIONS = ["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
N = 130


def homes(run):
    start, mode, _ = RUNS[run]
    r = random.Random(977 + run)
    years = [start, start + 1, start + 2]
    P, B, H, info = {}, {}, {}, []

    def adult(name, h, simple):
        age = r.choice([22, 30, 45, 58]) if simple else r.choice([19, 30, 45, 58, 67, 74, 75, 80])
        d = {"age": {y: age for y in years}}

        def each(var, draw):
            d[var] = {y: draw() for y in years}

        pay = r.choice([0, 0, 2000, 9000, 12570, 15000, 30000, 48000, 99000, 118000, 160000, 260000])
        each("employment_income", lambda: r.choice([pay, pay, pay, 0, round(pay * 1.1, 2)]))
        profit = r.choice([0, 0, 500, 1000, 1001, 5000, 14000, 40000, 90000])
        each("self_employment_income", lambda: r.choice([profit, profit, 0, 800, 7000, 25000]))
        known = r.random() < 0.5
        d["self_employment_gross_receipts"] = {
            y: (d["self_employment_income"][y] + r.choice([0, 100, 600, 3000]) if known else 0)
            for y in years
        }
        net = r.random() < 0.5
        each("employee_pension_contributions", lambda: r.choice([0, 1000, 5000, 15000]) if net else 0)
        if mode != "none":
            loss = r.choice([0, 0, 200, 5000, 10000, 60000, 120000, -200])
            if mode in ("zeros", "opening"):
                each("trading_loss", lambda: r.choice([loss, 0, 0, 500, 3000]))
            else:
                d["trading_loss"] = {start: loss}
            if mode == "opening":
                d["loss_relief"] = {start + 1: r.choice([0, 0, 1500, 7000, 40000])}
        if not simple:
            each("personal_pension_contributions", lambda: r.choice([0, 0, 1000, 4000]))
            each("savings_interest_income", lambda: r.choice([0, 0, 300, 3000]))
            each("dividend_income", lambda: r.choice([0, 0, 400, 12000]))
            each("property_income", lambda: r.choice([0, 0, 6000]))
            each("gift_aid", lambda: r.choice([0, 0, 200]))
            each("capital_allowances", lambda: r.choice([0, 0, 0, 300]))
            each("miscellaneous_income", lambda: r.choice([0, 0, 700]))
            d["income_not_otherwise_charged"] = dict(d["miscellaneous_income"])
            each("capital_gains", lambda: r.choice([0, 0, 0, 20000]))
            status = r.choice(["UNKNOWN", "UNKNOWN", "CLAIMANT", "NON_CLAIMANT"])
            d["trading_allowance_claim_status"] = {y: status for y in years}
            plan = r.choice(["NONE", "NONE", "PLAN_1", "PLAN_2"])
            d["student_loan_plan"] = {y: plan for y in years}
            for v in ("charitable_investment_gifts", "payroll_giving"):
                each(v, lambda: r.choice([0, 0, 0, 0, 500]))
        P[name] = d
        info.append((h, simple))

    if mode == "sweep":
        for h in range(N):
            for tag in "abcd":
                pay = r.choice([0, 0, 0, 3000, 20000])
                profit = [r.choice([0, 0, 900, 3000]), r.choice([800, 3000, 10000, 20000]), r.choice([800, 5000, 30000])]
                more = [r.choice([0, 0, 200, 700, 1500, 9000]) for _ in years]
                P[f"{tag}{h}"] = {
                    "age": {y: 40 for y in years},
                    "employment_income": {y: pay for y in years},
                    "self_employment_income": dict(zip(years, profit)),
                    "self_employment_gross_receipts": {y: a + b for y, a, b in zip(years, profit, more)},
                    "trading_loss": dict(zip(years, [r.choice([0, 2000, 10000, 30000]), r.choice([0, 0, 300, 500, 900, 1500]), 0])),
                }
                info.append((h, True))
            B[f"u{h}"] = {"members": [f"a{h}", f"b{h}"]}
            B[f"v{h}"] = {"members": [f"c{h}", f"d{h}"]}
            H[f"h{h}"] = {"members": [f"{t}{h}" for t in "abcd"], "region": {y: REGIONS[h % 5] for y in years}}
        return years, P, B, H, info
    for h in range(N):
        simple = r.random() < 0.45
        kids = 0 if simple else r.choice([0, 0, 1, 3])
        first = [f"a{h}"]
        adult(first[0], h, simple)
        if not simple and r.random() < 0.6:
            first.append(f"b{h}")
            adult(first[-1], h, False)
        for k in range(kids):
            first.append(f"c{h}_{k}")
            P[first[-1]] = {"age": {y: 2 + 4 * k for y in years}}
            info.append((h, False))
        uc = r.random() < 0.7
        B[f"u{h}"] = {
            "members": first,
            "would_claim_uc": {y: uc for y in years},
        }
        members = list(first)
        if simple:
            pass
        elif r.random() < 0.3:
            members.append(f"d{h}")
            adult(members[-1], h, False)
            if r.random() < 0.5:
                P[members[-1]]["age"] = {y: 19 for y in years}
                P[members[-1]]["current_education"] = {y: "TERTIARY" for y in years}
            B[f"v{h}"] = {"members": [members[-1]]}
        H[f"h{h}"] = {
            "members": members,
            "region": {y: REGIONS[h % 5] for y in years},
            "tenure_type": {y: r.choice(["RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"]) for y in years},
            "rent": {y: r.choice([0, 7000]) for y in years},
        }
    return years, P, B, H, info


def calculate_side(run, out):
    import warnings

    warnings.filterwarnings("ignore")
    import policyengine_uk
    from policyengine_uk import Simulation

    years, P, B, H, info = homes(run)
    reform = RUNS[run][2]
    if reform:
        reform = {k: {f"{y}": v for y in years} for k, v in reform.items()}
    sim = Simulation(situation={"people": P, "benunits": B, "households": H}, reform=reform)
    system = sim.tax_benefit_system
    result, errors, began = {}, {}, time.time()
    order = ["income_tax", "loss_relief", "household_net_income"]
    order += sorted(set(system.variables) - set(order))
    for year in years + [years[-1] + 1]:
        for name in order:
            variable = system.variables[name]
            period = f"{year}-06" if variable.definition_period == "month" else year
            if variable.definition_period not in ("month", "year"):
                continue
            if year == years[-1] + 1 and name not in ("loss_relief", "income_tax", "ni_class_4"):
                continue
            try:
                value = np.asarray(sim.calculate(name, period))
                result[name, year] = value, variable.entity.key
            except Exception as error:
                errors[name, year] = type(error).__name__
    with open(out, "wb") as f:
        pickle.dump((policyengine_uk.__file__, result, errors, time.time() - began), f)


def main_tree():
    root = "/tmp/zz-main"
    with open("/tmp/zz-main.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not os.path.exists(root + "/done"):
            subprocess.run(["git", "fetch", "--quiet", "--depth=1", "https://github.com/PolicyEngine/policyengine-uk", MAIN], check=True)
            os.makedirs(root)
            tar = subprocess.run(["git", "archive", MAIN], check=True, capture_output=True).stdout
            subprocess.run(["tar", "x", "-C", root], input=tar, check=True)
            open(root + "/done", "w").close()
    return root


def side(run, root):
    out = f"/tmp/zz-{run}-{os.path.basename(root)}.pickle"
    env = dict(os.environ, PYTHONPATH=root)
    done = subprocess.run([sys.executable, os.path.abspath(__file__), str(run), out, root], cwd=root, env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-1500:]
    with open(out, "rb") as f:
        found = pickle.load(f)
    assert found[0].startswith(root + "/"), found[0]
    return found


UK = {  # allowance, basic band, higher limit
    2015: (10600, 31785, 150000), 2016: (11000, 32000, 150000), 2017: (11500, 33500, 150000),
    2018: (11850, 34500, 150000), 2019: (12500, 37500, 150000), 2020: (12500, 37500, 150000),
    2021: (12570, 37700, 150000), 2022: (12570, 37700, 150000), 2023: (12570, 37700, 125140),
}


def hand_tax(income, year, allowance=None):
    pa, basic, high = UK[min(year, 2023)]
    pa = allowance or pa
    pa = max(0, np.ceil(pa - max(0, income - 100000) / 2))
    left = max(0, income - pa)
    return 0.2 * min(left, basic) + 0.4 * max(0, min(left, high) - basic) + 0.45 * max(0, left - high), pa


def compare(run):
    years, P, B, H, info = homes(run)
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    old, new = side(run, main_tree()), side(run, here)
    lines = [f"RUN {run} {RUNS[run]} people {len(P)} secs {old[3]:.0f} {new[3]:.0f} vars {len(new[1])} errors {len(old[2])} {len(new[2])} differ {sorted(set(old[2].items()) ^ set(new[2].items()))[:6]}"]
    names, home = list(P), np.array([h for h, _ in info])
    simple = np.array([s for _, s in info])
    units = np.array([int(b[1:]) for b in B])
    first = {n: i for i, n in enumerate(names)}
    get = lambda n, v, y, d=0: P[n].get(v, {}).get(y, d)
    # Kinds of person, by what was entered up to each year.
    summary = {}
    for year in years:
        loss = np.array([any(P[n].get(v, {}).get(y, 0) > 0 for v in ("trading_loss", "loss_relief") for y in years if y <= year) for n in names])
        minus = np.array([any(P[n].get("trading_loss", {}).get(y, 0) < 0 for y in years if y <= year) for n in names])
        pension = np.array([get(n, "employee_pension_contributions", year) > 0 for n in names])
        kind = {}
        for h in range(N):
            at = home == h
            kind[h] = ("L" if loss[at].any() else "") + ("N" if minus[at].any() else "") + ("P" if pension[at].any() else "") or "-"
        for (name, y), (after, entity) in new[1].items():
            if y != year or (name, y) not in old[1]:
                continue
            before = old[1][name, y][0]
            if after.dtype.kind in "fiu" and before.dtype.kind in "fiu":
                gap = np.nan_to_num(after.astype(float) - before.astype(float))
                changed = ~(np.abs(gap) <= 0.02) & (after != before)
            else:
                gap = changed = (after != before)
            if not np.any(changed):
                continue
            where = {"person": home, "benunit": units, "household": np.arange(N)}.get(entity)
            for i in np.flatnonzero(changed):
                k = kind[where[i]] if where is not None else "?"
                s = summary.setdefault((k, name), [0, 0, 0.0, 0.0, None])
                g = float(gap[i])
                s[0 if g > 0 else 1] += 1
                if g > s[2]:
                    s[2] = g
                if g < s[3]:
                    s[3] = g
                    s[4] = (year, int(where[i]) if where is not None else -1)
    for k in ("-", "P"):
        lines.append(f"kind {k}: " + "; ".join(f"{v} +{s[0]}-{s[1]} [{s[3]:.0f},{s[2]:.0f}]" for (kk, v), s in summary.items() if kk == k))
    for k in ("NP", "N"):
        got = [(v, s) for (kk, v), s in summary.items() if kk == k]
        lines.append(f"kind {k}: {len(got)} " + "; ".join(f"{v} +{s[0]}-{s[1]} [{s[3]:.0f},{s[2]:.0f}]" for v, s in got if v in KEY))
    for k in sorted({kk for kk, _ in summary}):
        if "L" in k:
            got = [(v, s) for (kk, v), s in summary.items() if kk == k]
            lines.append(f"kind {k}: {len(got)} vars; " + "; ".join(f"{v} +{s[0]}-{s[1]} [{s[3]:.0f},{s[2]:.0f}]" for v, s in got if v in KEY))
    every = {}
    for (kk, v), s in summary.items():
        every[v] = every.get(v, 0) + s[0] + s[1]
    lines.append("ALL " + " ".join(f"{v}:{c}" for v, c in sorted(every.items()) if v not in SEEN))
    for y in years:
        for v in ("trading_allowance_deduction", "ni_class_4"):
            a, b = old[1][v, y][0].astype(float), new[1][v, y][0].astype(float)
            for i in np.flatnonzero(np.abs(a - b) > 0.02)[:6]:
                n = names[i]
                lines.append(f"{v} {y} {n} main {a[i]:.2f} branch {b[i]:.2f} " + " ".join(f"{k[:22]}={list(P[n].get(k, {}).values())}" for k in ("self_employment_income", "self_employment_gross_receipts", "trading_loss", "loss_relief", "capital_allowances", "trading_allowance_claim_status")))
        a, b = old[1]["income_tax", y][0].astype(float), new[1]["income_tax", y][0].astype(float)
        if RUNS[run][1] == "zeros":
            for i in np.flatnonzero(b - a > 0.02)[:5]:
                n = names[i]
                lines.append(f"UP {y} {n} {REGIONS[home[i] % 5]} main {a[i]:.2f} branch {b[i]:.2f} " + " ".join(f"{k}={v.get(y)}" for k, v in P[n].items() if v.get(y)) + " LOSSES " + str(P[n].get("trading_loss")) + " " + " ".join(f"{v}:{old[1][v, y][0][i]:.0f}>{new[1][v, y][0][i]:.0f}" for v in ("trading_allowance_deduction", "loss_relief", "trade_loss_relief_against_general_income", "net_income", "allowances", "adjusted_net_income", "personal_allowance", "marriage_allowance", "taxable_self_employment_income", "savings_income_tax", "earned_income_tax", "dividend_income_tax") if (v, y) in old[1]))
    if RUNS[run][1] == "sweep":
        tot = lambda f, v: sum(f[v, y][0].astype(float) for y in years)
        d4, di = tot(new[1], "ni_class_4") - tot(old[1], "ni_class_4"), tot(new[1], "income_tax") - tot(old[1], "income_tax")
        lines.append(f"sweep over 3 years: people {len(names)}; class 4 up {(d4 > .02).sum()} down {(d4 < -.02).sum()} most {d4.max():.2f} least {d4.min():.2f}; income tax up {(di > .02).sum()} down {(di < -.02).sum()} most {di.max():.2f}; both together up {(d4 + di > .02).sum()} most {(d4 + di).max():.2f}")
    # A separate ledger, and the tax bills of simple homes by hand.
    pa_reform = RUNS[run][2] and RUNS[run][2][PA]
    for label, found in (("main", old[1]), ("branch", new[1])):
        at = lambda v, y: found[v, y][0].astype(float)
        count = bad = taxed = badtax = unused = badunused = c4 = badc4 = 0
        worst = []
        for n in names:
            if "employment_income" not in P[n]:
                continue
            i, stock = first[n], 0.0
            for y in years + [years[-1] + 1]:
                stock = get(n, "loss_relief", y, stock)
                count += 1
                if abs(at("loss_relief", y)[i] - stock) > 0.06:
                    bad += 1
                    worst.append((n, y, "open", round(stock), round(at("loss_relief", y)[i])))
                    stock = max(0, at("loss_relief", y)[i])
                if y > years[-1]:
                    continue
                deductions = at("trading_allowance_deduction", y)[i] + at("capital_allowances", y)[i]
                profit = max(0, get(n, "self_employment_income", y) - deductions)
                used = min(stock, profit)
                loss = max(0, get(n, "trading_loss", y)) * (at("uses_trading_allowance", y)[i] == 0)
                old_enough = P[n]["age"][y] < 75
                net = old_enough * min(get(n, "employee_pension_contributions", y), at("taxable_employment_income", y)[i])
                before = at("net_income_before_trade_loss_relief", y)[i]
                general = min(loss, at("income_tax_relief_cap", y)[i], max(0, before - net))
                count += 1
                if abs(at("trade_loss_relief_against_general_income", y)[i] - general) > 0.06 or abs(at("taxable_self_employment_income", y)[i] - (profit - used)) > 0.06:
                    bad += 1
                    worst.append((n, y, "relief", round(general), round(at("trade_loss_relief_against_general_income", y)[i])))
                stock += loss - general - used
                # Income left for the allowance, and what isn't used of it.
                step3 = max(0, before - general - min(get(n, "employee_pension_contributions", y), at("pension_contributions_relief", y)[i]))
                want = max(0, at("personal_allowance", y)[i] - step3)
                unused += 1
                if abs(at("unused_personal_allowance", y)[i] - want) > 0.06:
                    badunused += 1
                    if label == "branch":
                        worst.append((n, y, "unused", round(want), round(at("unused_personal_allowance", y)[i])))
                h = info[i][0]
                if info[i][1] and REGIONS[h % 5] not in ("SCOTLAND",) and y >= 2015 and P[n]["age"][y] < 60:
                    taxed += 1
                    pay = get(n, "employment_income", y)
                    income = max(0, pay + profit - used - general - old_enough * min(get(n, "employee_pension_contributions", y), pay + profit))
                    tax, _ = hand_tax(income, y, pa_reform)
                    if abs(at("income_tax", y)[i] - tax) > 0.6:
                        badtax += 1
                        if label == "branch":
                            worst.append((n, y, "tax", round(tax), round(at("income_tax", y)[i]), {k: v.get(y) for k, v in P[n].items()}))
        lines.append(f"{label}: ledger {bad}/{count} tax {badtax}/{taxed} unused {badunused}/{unused}")
        if label == "branch":
            lines += [str(w) for w in worst[:7]]
    return lines


SEEN = """household_income_decile income_decile earned_income_tax earned_taxable_income gov_tax gov_balance""".split()
KEY = {"income_tax", "national_insurance", "ni_class_4", "ni_class_2", "household_net_income", "hbai_household_net_income", "universal_credit", "housing_benefit", "pension_credit", "council_tax_benefit", "child_benefit_HITC", "student_loan_repayment", "capital_gains_tax", "gov_balance", "maintenance_loan_household_income", "adjusted_net_income", "trading_allowance_deduction", "unused_personal_allowance", "personal_pension_contributions_tax", "marriage_allowance", "working_tax_credit", "child_tax_credit"}


if __name__ == "__main__":
    sys.path[:] = [sys.argv[3]] + [p for p in sys.path if not p.endswith("policyengine_uk/tests")]
    calculate_side(int(sys.argv[1]), sys.argv[2])
else:
    import pytest

    @pytest.mark.parametrize("run", range(len(RUNS)), ids=[f"r{n:02d}" for n in range(len(RUNS))])
    def test_table(run):
        import base64
        import zlib

        text = "\n".join(line[:9000] for line in compare(run))
        packed = base64.b64encode(zlib.compress(text.encode(), 9)).decode()
        rows = [f"Z{run:02d}{k:02d}:" + packed[380 * k : 380 * k + 380] for k in range(len(packed) // 380 + 1)]
        pytest.fail("\n".join(rows), pytrace=False)
