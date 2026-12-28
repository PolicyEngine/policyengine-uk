import importlib.util, json, os, subprocess, sys, tempfile
from collections import Counter, defaultdict
from pathlib import Path
import pytest
HERE = Path(__file__).parent
BASE = "da0635c1656014bc82620012f48a241d198f4cfe"
YEARS = [str(y) for y in range(2022, 2028)]


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def tree(commit):
    where = tempfile.mkdtemp()
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", commit], check=True)
    subprocess.run(["git", "--work-tree", where, "checkout", "-q", commit, "--", "."], check=True, env={**os.environ, "GIT_INDEX_FILE": where + "/.idx"})
    return where


def run(where):
    out = tempfile.mktemp()
    subprocess.run([sys.executable, str(HERE / "zz_homes.py"), out, *YEARS], check=True, cwd=where, env={**os.environ, "PYTHONPATH": where})
    return json.load(open(out))


def test_sample():
    homes, hand = load("zz_homes"), load("zz_hand")
    head, base = run(str(HERE.parents[1])), run(tree(BASE))
    lines = [f"{head['2022']['file']} | {base['2022']['file']}"]
    count, groups, worst = Counter(), defaultdict(list), []
    taxgap = []; off = []
    awards = Counter(); award_moves = []
    for y in YEARS:
        year = int(y)
        for k, h in enumerate(homes.homes(year)):
            a, b, n = head[y]["homes"][k], base[y]["homes"][k], h["nation"]
            d1, d0 = a["council_tax_reduction_tax_deduction"], b["council_tax_reduction_tax_deduction"]
            w1, w0 = a["simulated_council_tax_reduction_benunit"], b["simulated_council_tax_reduction_benunit"]
            get = lambda p, x: p.get(x, 0)
            share = [get(p, "part_2_capital_income") if get(p, "part_2_capital_value") <= 10_000 else 0 for p in h["people"]]
            pay = [get(p, "employment_income_before_lsr") for p in h["people"]]; trade = [get(p, "self_employment_income") for p in h["people"]]
            pens = [get(p, "state_pension_reported") + get(p, "private_pension_income") for p in h["people"]]
            sup = [get(p, "carers_allowance_supplement") for p in h["people"]]
            inc = [dict(earned=pens[i] + pay[i] + sup[i], rent=get(p, "property_income"), costs=get(p, "property_finance_costs"), savings=get(p, "savings_interest_income"), dividends=get(p, "dividend_income")) for i, p in enumerate(h["people"])]
            old = [p["age"] >= 66 for p in h["people"]]
            scot = hand.SCOT.get(year) or [tuple(x) for x in head[y]["scotland"]]
            kind = f"{'couple' if len(pens) > 1 else 'single'}{' pay' if any(pay) else ''}{' trade' if any(trade) else ''}{' uncounted' if any(i['rent'] + i['savings'] + i['dividends'] for i in inc) or any(sup) else ''}{' child' if h['kind']['child'] else ''}{' share left out' if any(share) else ' share counted' if any(get(p, 'part_2_capital_income') for p in h['people']) else ''}"
            if not a["council_tax_reduction_pensioner"] or n == "NORTHERN_IRELAND":
                count["no pensioner scheme: " + ("same" if abs(d1 - d0) < .005 and abs(w1 - w0) < .005 else "MOVED")] += 1; continue
            both = any(pay) and any(trade)
            if both: inc = [{**i, "earned": i["earned"] + t} for i, t in zip(inc, trade)]
            taxes, giver, _ = hand.couple(inc, old, h["married"], year, n, scot)
            law = hand.on_counted([p + q - s for p, q, s in zip(pens, pay, share)], inc, old, year, n, scot, giver, taxes)
            extra = sum(a["ni_class_1_employee"]) + sum(a["council_tax_reduction_scotland_self_employment_deductions" if n == "SCOTLAND" else "pension_credit_self_employment_deductions"])
            law += extra
            if h["kind"]["child"]:
                totals = [i["earned"] + i["rent"] + i["savings"] + i["dividends"] for i in inc]
                with_pay = hand.child_charge(a["child_benefit"], totals, year); without = hand.child_charge(a["child_benefit"], [t - q for t, q in zip(totals, pay)], year)
                if not any(trade): taxes = [*taxes, with_pay]
                law += with_pay - without
            if not any(trade):
                gap = sum(taxes) - sum(a["income_tax_before_winter_fuel_payment_charge"])
                if abs(gap) > .05: taxgap.append((abs(gap), f"TAX {year} {n[:3]} hand {sum(taxes):.2f} model {sum(a['income_tax_before_winter_fuel_payment_charge']):.2f} {h['people']} m={h['married']}"))
            e1, e0 = abs(d1 - law), abs(d0 - law)
            verdict = "equal" if abs(e1 - e0) < .02 else "nearer" if e1 < e0 else "FURTHER"
            groups[kind].append(verdict + (" exact" if e1 < .03 else ""))
            if e1 >= .03: off.append((d1 - law, kind, year, n[:3], w1 > 0))
            count[verdict] += 1; count["exact now"] += e1 < .03; count["exact on main"] += e0 < .03
            I, A = a["council_tax_reduction_applicable_income"], a["council_tax_reduction_applicable_amount"]
            if w1 > 0 or w0 > 0:
                full = w1 + .2 * max(0, I - A)
                right = max(0, full - .2 * max(0, I + d1 - law - A)) if w1 > 0 else None
                if right is not None:
                    f1, f0 = abs(w1 - right), abs(w0 - right)
                    v = "equal" if abs(f1 - f0) < .02 else "nearer" if f1 < f0 else "FURTHER"
                    awards[v] += 1; award_moves.append((w1 - w0, v, year, n))
                else: awards["nil now"] += 1
            if abs(d1 - d0) >= .02 or verdict == "FURTHER":
                worst.append((e1 - e0, f"{verdict} {year} {n[:3]} {kind} main {d0:.2f} now {d1:.2f} hand {law:.2f} award {w0:.2f}->{w1:.2f} giver={giver} {h['people']} m={h['married']}"))
    lines.append(str(dict(count))); lines.append("awards " + str(dict(awards)))
    for g, v in sorted(groups.items()): lines.append(f"{g}: {dict(Counter(v))}")
    lines = [lines[0], lines[-1]] if False else lines
    over = [o for o in off if o[0] > 0]
    lines = [str(dict(count)), f"off {len(off)}: too much {len(over)}, max {max(off)}, too little {len(off) - len(over)}, min {min(off)}, median {sorted(abs(o[0]) for o in off)[len(off) // 2]:.2f}; with an award {sum(o[4] for o in off)}, max {max([o for o in off if o[4]])}", str(Counter(o[1] for o in off))]
    pytest.fail("\n".join(x[:900] for x in lines), pytrace=False)


def test_probe():
    lines = []
    for name, where in {"head": str(HERE.parents[1]), "base": tree(BASE)}.items():
        r = subprocess.run([sys.executable, str(HERE / "zz_probe.py")], cwd=where, env={**os.environ, "PYTHONPATH": where}, capture_output=True, text=True)
        lines += [name, r.stdout if r.returncode == 0 else r.stderr[-900:]]
    pytest.fail("\n".join(lines), pytrace=False)
