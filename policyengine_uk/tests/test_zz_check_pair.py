"""Throwaway comparison of main and the joined change on made-up families."""
import json, os, subprocess, sys
from fractions import Fraction as Fr
from pathlib import Path

import numpy as np

MAIN = "382c7826fe0f1920923489c96332cdee66cb1379"
SEED = 71228
PREV = "tax_credits_previous_year_income"
W_THR = {**{y: 6420 for y in range(2015, 2020)}, 2020: 6530, 2021: 6565, 2022: 6770, 2023: 7455, 2024: 7955}
C_THR = {**{y: 16105 for y in range(2015, 2020)}, 2020: 16385, 2021: 16480, 2022: 17005, 2023: 18725, 2024: 19995}
RISE = {y: 500000 if y == 2015 else 250000 for y in range(2015, 2025)}
FALL = 250000
NATIONS = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
KINDS = ["wtc", "both", "both", "ctc", "ctc"]


def adult(rng, main_earner, worker, scale):
    a = {}
    def put(k, hi, p):
        if rng.random() < p:
            a[k] = int(rng.integers(1, hi * 100))
    if main_earner:
        a["employment_income"] = int(rng.integers(0, int(scale * 100)))
    else:
        put("employment_income", 14000, 0.5)
    put("self_employment_income", 6000, 0.12)
    put("savings_interest_income", 900, 0.25)
    put("other_investment_income", 2500, 0.3)
    put("dividend_income", 900, 0.12)
    put("private_pension_income", 3000, 0.07)
    put("property_income", 4000, 0.08)
    put("statutory_sick_pay", 2000, 0.15)
    put("esa_contrib_reported", 2500, 0.05)
    put("personal_pension_contributions", 4000, 0.3)
    put("employee_pension_contributions", 3000, 0.35)
    put("gift_aid", 900, 0.35)
    put("trading_loss", 3000, 0.07)
    if a.get("employment_income", 0) > 200000:
        put("payroll_giving", 400, 0.1)
    if rng.random() < 0.08:
        weeks = int(rng.integers(2, 34))
        week = int(rng.integers(10000, 60000))
        a["statutory_maternity_pay"] = weeks * week
        a["statutory_maternity_pay_weeks"] = weeks
    return a


def income(adults):
    """SI 2002/2006 reg 3 in exact pence."""
    g = lambda k: sum(a.get(k, 0) for a in adults)
    one = g("savings_interest_income") + g("other_investment_income") + g("dividend_income") + g("private_pension_income") + g("property_income")
    one = max(one - 30000, 0)
    two = g("employment_income") - g("payroll_giving") + g("statutory_sick_pay") + g("esa_contrib_reported")
    two += sum(max(a.get("statutory_maternity_pay", 0) - 10000 * a.get("statutory_maternity_pay_weeks", 0), 0) for a in adults)
    total = one + two + g("self_employment_income") - g("trading_loss")
    total -= g("personal_pension_contributions") + g("employee_pension_contributions") + Fr(5, 4) * g("gift_aid")
    return max(Fr(total), Fr(0))


def relevant(now, last, year):
    """TCA 2002 s.7(3)(a) to (e)."""
    if now > last:
        return Fr(last) if now - last <= RISE[year] else now - RISE[year]
    if last > now:
        return Fr(last) if last - now <= FALL else now + FALL
    return now


def award(inc, wmax, cmax, year):
    """SI 2002/2008 regs 7 to 9, whole year, in pence."""
    inc = inc.numerator // inc.denominator
    cut = lambda thr: (max(inc - thr, 0) * 41) // 100
    wthr = W_THR[year] * 100
    w = max(wmax - cut(wthr), 0) if wmax else 0
    c = 0
    if cmax:
        thr = C_THR[year] * 100
        if wmax:
            thr = max(thr, wthr + -(-wmax * 100 // 41))
        c = max(cmax - cut(thr), 0)
    return 0 if w + c < 2600 else w + c


def families(year, n=320):
    rng = np.random.default_rng([SEED, year])
    out = []
    for i in range(n):
        kind = KINDS[i % 5]
        couple = bool(rng.random() < 0.5)
        scale = {"wtc": 20000, "both": 42000, "ctc": 42000}[kind]
        for _ in range(60):
            adults = [adult(rng, True, True, scale)] + ([adult(rng, False, False, scale)] if couple else [])
            now = income(adults)
            if now < scale * 100 or rng.random() < 0.05:
                break
        way = ["rise", "fall", "same"][i // 5 % 3]
        exact = i // 15 % 4
        limit = RISE[year] if way == "rise" else FALL
        d = {0: limit, 1: limit + 1, 2: max(limit - 1, 0), 3: int(rng.integers(1, 1200000))}[exact] if way != "same" else 0
        n0 = now.numerator // now.denominator
        last = n0 - d if way == "rise" else n0 + d
        if way == "same":
            last = now
        last = max(Fr(last), Fr(0))
        kids = [] if kind == "wtc" else [int(rng.integers(0, 16)) for _ in range(int(rng.integers(1, 4)))]
        kid_in = []
        for a in kids:
            k = {"age": a}
            if rng.random() < 0.25:
                for v, hi in (("savings_interest_income", 500), ("other_investment_income", 900), ("gift_aid", 200), ("personal_pension_contributions", 800), ("statutory_sick_pay", 100)):
                    if rng.random() < 0.5:
                        k[v] = int(rng.integers(1, hi * 100)) / 100
            if a > 12 and rng.random() < 0.3:
                k["employment_income"] = int(rng.integers(1, 200000)) / 100
            if kind == "both" and rng.random() < 0.4:
                k["childcare_expenses"] = int(rng.integers(52000, 700000)) / 100
            kid_in.append(k)
        out.append(dict(year=year, kind=kind, couple=couple, adults=adults, kids=kid_in, way=way, exact=exact, now=str(now), last=str(last),
                        disabled=bool(rng.random() < 0.08), passported=bool(rng.random() < 0.04), nation=NATIONS[int(rng.integers(4))]))
    return out


def situation(fams, entered):
    y = fams[0]["year"]
    people, units, homes = {}, {}, {}
    h = 0
    for i, f in enumerate(fams):
        names = []
        for j, a in enumerate(f["adults"]):
            p = {k: {y: (v if k.endswith("weeks") else v / 100)} for k, v in a.items()}
            p["age"] = {y: 31 + (i * 7) % 25 + j}
            if f["kind"] == "ctc":
                p["hours_worked"] = {y: 0}
            else:
                p["hours_worked"] = {y: 52 * 30 if j == 0 else 0}
                if j == 0:
                    p["working_tax_credit_reported"] = {y: 1}
            if j == 0 and f["kind"] != "wtc":
                p["child_tax_credit_reported"] = {y: 1}
            if j == 0:
                p["is_benunit_head"] = {y: True}
                if f["disabled"]:
                    p["is_disabled_for_benefits"] = {y: True}
            people[f"a{i}_{j}"] = p
            names.append(f"a{i}_{j}")
        for j, k in enumerate(f["kids"]):
            people[f"k{i}_{j}"] = {a: {y: v} for a, v in k.items()}
            names.append(f"k{i}_{j}")
        u = {"members": names, "is_married": {y: f["couple"]}, "would_claim_uc": {y: False}, "would_claim_WTC": {y: True}, "would_claim_CTC": {y: True}}
        u["income_support"] = {y: 1000.0 if f["passported"] else 0.0}
        if entered:
            u[PREV] = {y: float(Fr(f["last"]) / 100)}
        units[f"u{i}"] = u
        if i % 4 == 3 and homes:  # shares a home with the family before
            homes[f"h{h}"]["members"] += names
        else:
            h += 1
            homes[f"h{h}"] = {"members": list(names), "country": {y: f["nation"]}}
    return {"people": people, "benunits": units, "households": homes}


W2 = "meets_working_tax_credit_criteria_for_targeted_childcare_entitlement"
C2 = "meets_child_tax_credit_criteria_for_targeted_childcare_entitlement"
WANT = ["tax_credits", "working_tax_credit", "child_tax_credit", "WTC_maximum_rate", "CTC_maximum_rate", "tax_credits_current_year_income", "tax_credits_applicable_income", W2, C2]


def one(Simulation, y, adults, kids=(), unit=None, want=("tax_credits",)):
    people = {f"a{j}": {k: {y: v} for k, v in a.items()} for j, a in enumerate(adults)}
    people.update({f"k{j}": {"age": {y: a}} for j, a in enumerate(kids)})
    s = Simulation(situation={"people": people, "benunits": {"u": {"members": list(people), "would_claim_uc": {y: False}, **{k: {y: v} for k, v in (unit or {}).items()}}},
                              "households": {"h": {"members": list(people), "country": {y: "ENGLAND"}}}})
    return [round(float(s.calculate(w, y)[0]), 2) for w in want]


def driver(out):
    import policyengine_uk
    from policyengine_uk import Simulation
    res = {"file": policyengine_uk.__file__, "runs": {}}
    pair = "check_pair" in res["file"] or Path(res["file"]).parent.joinpath("variables/gov/dwp/tax_credits_relevant_income.py").exists()
    res["pair"] = pair
    for y in range(2015, 2025):
        fams = families(y)
        for entered in ([False, True] if pair else [False]):
            s = Simulation(situation=situation(fams, entered))
            res["runs"][f"{y}{'e' if entered else ''}"] = {w: [float(x) for x in np.asarray(s.calculate(w, y))] for w in WANT}
    P = lambda last: {PREV: last} if pair and last is not None else {}
    old = {"age": 60, "hours_worked": 832, "working_tax_credit_reported": 1}
    r = {}
    T = "tax_credits_current_year_income"
    for n, a in {"other inv": (10000, {"other_investment_income": 1000}), "pension": (10000, {"personal_pension_contributions": 1000}), "gift": (13000, {"gift_aid": 80}),
                 "ssp": (10000, {"statutory_sick_pay": 1000}), "ssp+pens": (10000, {"statutory_sick_pay": 1000, "personal_pension_contributions": 1000}), "ssp-500": (10000, {"statutory_sick_pay": -500})}.items():
        r[n] = one(Simulation, 2024, [{**old, "employment_income": a[0], **a[1]}])
    for pay in (16191, 16190.01, 16190, 16189.99):
        r[f"mother {pay}"] = one(Simulation, 2024, [{"age": 30, "employment_income": pay, "statutory_maternity_pay": 1800, "statutory_maternity_pay_weeks": 10, "personal_pension_contributions": 800, "child_tax_credit_reported": 1}], (2,), want=(T, C2))
    r["18,700"] = one(Simulation, 2024, [{"age": 40, "employment_income": 20000, "payroll_giving": 700, "other_investment_income": 800, "personal_pension_contributions": 1000, "gift_aid": 80}], want=(T,))
    r["16,190 couple"] = one(Simulation, 2024, [{"age": 40, "employment_income": 43095.12, "employee_pension_contributions": 2000.08, "personal_pension_contributions": 33000.04}] * 2, unit={"is_married": True}, want=(T,))
    both = {"age": 35, "working_tax_credit_reported": 1, "child_tax_credit_reported": 1}
    c = {"age": 35, "child_tax_credit_reported": 1}
    for n, last, a in [("20>21 ssp", 20000, {**c, "employment_income": 20000, "statutory_sick_pay": 1000}), ("20>24", 20000, {**both, "hours_worked": 1560, "employment_income": 24000}),
                       ("24>20", 24000, {**both, "hours_worked": 1560, "employment_income": 20000}), ("gift 13,750 after 17,500", 17500, {**both, "hours_worked": 1040, "employment_income": 13750, "gift_aid": 160}),
                       ("29,700>27,200", 29700, {**c, "employment_income": 27200}), ("21,000>16,800", 21000, {**both, "hours_worked": 1040, "employment_income": 16800}),
                       ("21,000>18,000-1,200", 21000, {**both, "hours_worked": 1040, "employment_income": 18000, "personal_pension_contributions": 1200})]:
        r[n] = [one(Simulation, 2024, [a], (8,), P(l), ("tax_credits", "working_tax_credit")) for l in (None, last)]
    w60 = {**old, "employment_income": 11000, "personal_pension_contributions": 1000}
    r["60 pension"] = [one(Simulation, 2024, [w60], (), P(l)) for l in (None, 11000)]
    for inc in (15000, 60000):
        r[f"col {inc}"] = [one(Simulation, 2023, [{**c, "employment_income": inc}], (8,), {"cost_of_living_payment_february_2023_award": s} if s and pair else {}, ("cost_of_living_means_tested_payment", "tax_credits")) for s in (None, "HAD_NO_AWARD", "HAD_AWARD")]
    res["single"] = r
    Path(out).write_text(json.dumps(res))


def test_compare(tmp_path):
    root = Path(__file__).resolve().parents[2]
    git = lambda *a: subprocess.run(["git", "-C", str(root), *a], check=True, capture_output=True)
    git("fetch", "-q", "--depth", "1", "origin", MAIN)
    git("worktree", "add", "-q", "--detach", str(tmp_path / "main"), MAIN)
    jobs = []
    d = tmp_path / "zz_driver.py"
    d.write_text(Path(__file__).read_text())
    for where in (tmp_path / "main", root):
        o = tmp_path / f"{len(jobs)}.json"
        jobs.append((o, subprocess.Popen([sys.executable, str(d), str(o)], env={**os.environ, "PYTHONPATH": str(where)}, cwd=tmp_path, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)))
    got = []
    for o, j in jobs:
        said, _ = j.communicate()
        assert j.returncode == 0, said[-3000:]
        got.append(json.loads(o.read_text()))
    main, pair = got
    L = [f"{main['file']} pair={main['pair']}; {pair['file']} pair={pair['pair']}"]
    rows, maxdiff, crit = [], 0, {}
    for y in range(2015, 2025):
        fams, m, p, e = families(y), main["runs"][str(y)], pair["runs"][str(y)], pair["runs"][f"{y}e"]
        for i, f in enumerate(fams):
            wm, cm = (round(p[k][i] * 100) for k in ("WTC_maximum_rate", "CTC_maximum_rate"))
            maxdiff += any(abs(p[k][i] - m[k][i]) > 0.005 or abs(e[k][i] - p[k][i]) > 0.005 for k in ("WTC_maximum_rate", "CTC_maximum_rate"))
            now, last = Fr(f["now"]), Fr(f["last"])
            rel = relevant(now, last, y)
            law = award(Fr(0) if f["passported"] else rel, wm, cm, y) / 100
            plain = award(Fr(0) if f["passported"] else now, wm, cm, y) / 100
            rows.append(dict(f=f, law=law, plain=plain, m=m["tax_credits"][i], p=p["tax_credits"][i], e=e["tax_credits"][i], wm=wm, cm=cm,
                             inc=p["tax_credits_current_year_income"][i], minc=m["tax_credits_current_year_income"][i]))
            if law > 0 and wm and e["working_tax_credit"][i] > 0:
                right = rel <= 1619000
                for n, r in (("entered", e), ("not entered", p), ("main", m)):
                    ok = bool(r[W2][i]) == right
                    crit[n, ok] = crit.get((n, ok), 0) + 1
    L.append(f"families {len(rows)}; with an award by law {sum(r['law']>0 for r in rows)}; maximum rates differ {maxdiff}; passported {sum(r['f']['passported'] for r in rows)}; childcare {sum(any('childcare_expenses' in k for k in r['f']['kids']) for r in rows)}; no maximum {sum(not(r['wm'] or r['cm']) for r in rows)}")
    L.append(f"income: off the exact sum by over half a penny {sum(abs(r['inc']-float(Fr(r['f']['now'])/100))>0.0051 for r in rows)}; main {sum(abs(r['minc']-float(Fr(r['f']['now'])/100))>0.0051 for r in rows)}")
    L.append(f"WTC childcare criterion {crit}")
    for n, k in (("entered", "e"), ("not entered", "p")):
        for sel, t in [("all", lambda f: True)] + [(w, lambda f, w=w: f["way"] == w) for w in ("rise", "fall", "same")] + [("shared", None), ("exact limit", lambda f: f["way"] != "same" and f["exact"] < 3)] + ([(c, lambda f, c=c: f["nation"] == c) for c in NATIONS] + [("couple", lambda f: f["couple"]), ("single", lambda f: not f["couple"])] if k == "e" else []):
            if t is None:
                continue
            q = [r for r in rows if t(r["f"])]
            dm = [abs(r["m"] - r["law"]) for r in q]
            dn = [abs(r[k] - r["law"]) for r in q]
            near = [a - b for a, b in zip(dm, dn) if a - b > 0.006]
            far = [b - a for a, b in zip(dm, dn) if b - a > 0.006]
            L.append(f"{n} {sel}: n {len(q)} main wrong {sum(a>0.006 for a in dm)} nearer {len(near)} max {max(near,default=0):.2f} further {len(far)} max {max(far,default=0):.2f} right {sum(b<=0.006 for b in dn)}")
    off = [r for r in rows if abs(r["e"] - r["law"]) > 0.006]
    offp = [r for r in rows if abs(r["p"] - r["plain"]) > 0.006]
    L.append(f"entered and not the law's: {len(off)}; not entered and not this year's sum: {len(offp)}")
    bad = [r for r in rows if abs(r["inc"] - float(Fr(r["f"]["now"]) / 100)) > 0.0051 or abs(r["e"] - r["law"]) > 0.006]
    for r in bad[:12]:
        f = r["f"]
        d = r["inc"] - float(Fr(f["now"]) / 100)
        L.append(json.dumps([f["year"], f["way"], f["exact"], f["passported"], round(d, 4), r["inc"], round(r["minc"], 2), f["last"], [r["law"], r["m"], r["p"], r["e"]], f["adults"], [k["age"] for k in f["kids"]]]).replace("_income", "").replace("pension_contributions", "pc").replace('"', "")[:390])
    raise AssertionError("\n" + "\n".join(L))


if __name__ == "__main__":
    driver(sys.argv[1])
