"""Throwaway for a reading of the share-gift change. Not for merging."""
import copy
import sys
from collections import Counter
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0, str(Path(__file__).parent / "zz_c1"))
import zz_lib as z

G = "charitable_investment_gifts"
TAX = ["income_tax", "CB_HITC", "personal_allowance", "child_benefit", "marriage_allowance", "tax_free_childcare_meets_income_requirements", "extended_childcare_entitlement_meets_income_requirements"]
WIDE = TAX + ["adjusted_net_income", "net_income", "universal_credit", "pension_credit", "housing_benefit", "council_tax_benefit", "child_tax_credit", "tax_free_childcare", "extended_childcare_entitlement", "student_loan_repayment", "capital_gains_tax", "pension_annual_allowance", "maintenance_loan", "national_insurance", "household_net_income"]
REFORM = {"gov.hmrc.income_tax.allowances.personal_allowance.maximum_ANI": {"2015-01-01.2031-12-31": 70_000}}


def n(rng, lo, hi, zero=0.0):
    return 0 if rng.random() < zero else int(rng.integers(lo, hi))


def adult(rng, gifts=True, wide=False):
    pay = z.pick(rng, n(rng, 0, 20_000), n(rng, 20_000, 70_000), n(rng, 50_000, 130_000), n(rng, 90_000, 260_000))
    d = {"age": n(rng, 21, 62), "employment_income": pay}
    if rng.random() < 0.25:
        d["gift_aid"] = n(rng, 1, 4_000)
    if rng.random() < 0.25:
        d["employee_pension_contributions"] = min(n(rng, 1, 9_000), pay)
    elif rng.random() < 0.2:
        d["personal_pension_contributions"] = n(rng, 1, 3_600)
    if rng.random() < 0.3:
        d["savings_interest_income"] = n(rng, 1, 15_000)
        d["dividend_income"] = n(rng, 0, 30_000, 0.4)
    if gifts and rng.random() < 0.6:
        room = max(0, pay - d.get("employee_pension_contributions", 0) - 3_600)
        d[G] = min(room, z.pick(rng, n(rng, 1, 6_000), n(rng, 1, 40_000), max(0, pay - z.pick(rng, 50_000, 60_000, 80_000, 100_000, 125_140))))
    return d


def home(rng, wide):
    units = []
    for u in range(2 if rng.random() < 0.25 else 1):
        two = rng.random() < 0.6
        ps = [adult(rng) for _ in range(1 + two)]
        at = {"would_claim_child_benefit": True, "child_benefit_opts_out": bool(rng.random() < 0.25), "would_claim_uc": bool(rng.random() < 0.5)}
        if two:
            at["is_married"] = bool(rng.random() < 0.6)
            ps[1]["age"] = max(20, min(ps[0]["age"] + n(rng, -8, 8), 62))
            for p in ps:
                p["is_claimant_or_partner"] = True
        if wide:
            for p in ps:
                if rng.random() < 0.2:
                    p["self_employment_income"] = z.pick(rng, n(rng, 1, 50_000), -n(rng, 1, 9_000))
                if rng.random() < 0.1:
                    p["trading_loss"] = n(rng, 1, 30_000)
                if rng.random() < 0.15:
                    p["property_income"] = n(rng, 1, 20_000)
                    p["property_finance_costs"] = n(rng, 0, 9_000)
                if rng.random() < 0.15:
                    p["capital_gains"] = n(rng, 1, 60_000)
                if rng.random() < 0.25:
                    p["student_loan_plan"] = z.pick(rng, "PLAN_1", "PLAN_2", "PLAN_5")
                if rng.random() < 0.08:
                    p[G] = z.pick(rng, -n(rng, 1, 5_000), 3 * p["employment_income"] + 5)
                if rng.random() < 0.1:
                    p["age"] = n(rng, 67, 82)
                    p["state_pension"] = n(rng, 5_000, 12_000)
        for k in range(n(rng, 0, 4)):
            ps.append({"age": n(rng, 0, 15), **({"is_claimant_or_partner": False} if two else {})})
        units.append({"people": ps, "at": at})
    at = {"region": z.pick(rng, *z.REGIONS)}
    if wide and rng.random() < 0.3:
        at["rent"] = n(rng, 3_000, 15_000)
    return {"units": units, "at": at}


def as_pay(hs):
    hs = copy.deepcopy(hs)
    for h in hs:
        for u in h["units"]:
            for p in u["people"]:
                p["employment_income"] = p.get("employment_income", 0) - p.pop(G, 0)
    return hs


def donor(h):
    return any(p.get(G) for u in h["units"] for p in u["people"])


def test_same_as_pay():
    jobs = {}
    for y in range(2015, 2029):
        for r in (None, REFORM):
            if r and y % 4:
                continue
            hs = [home(np.random.default_rng([31, y, i]), False) for i in range(130)]
            jobs[y, bool(r), "gift"] = dict(homes=hs, year=y, vars=TAX, reform=r)
            jobs[y, bool(r), "pay"] = dict(homes=as_pay(hs), year=y, vars=TAX, reform=r)
    old, new = z.run_all(jobs)
    lines, c = [], Counter()
    for y, r, what in jobs:
        if what == "pay":
            continue
        hs = jobs[y, r, what]["homes"]
        k = {name: z.changed(hs, new[y, r, "pay"], src[y, r, "gift"], TAX[:5], 0.05) for name, src in (("main", old), ("branch", new))}
        c["homes"] += len(hs)
        c["donors"] += sum(map(donor, hs))
        for name in k:
            c[name + " differs"] += len(k[name])
        for h, d in list(k["branch"].items())[:3]:
            lines.append(f"{y} reform={r} DIFF {d} {[{k[:12]: v for k, v in p.items() if k[:2] != 'is'} for u in hs[h]['units'] for p in u['people'] if p['age'] > 19]} {hs[h]['at']}"[:395])
        lines.append(f"{y} reform={r}: main {len(k['main'])}, branch {len(k['branch'])} of {len(hs)}")
    pytest.fail(f"SAME AS PAY {dict(c)}\n" + "\n".join(lines), pytrace=False)


def test_moves():
    jobs = {}
    for y in range(2015, 2031):
        jobs[y] = dict(homes=[home(np.random.default_rng([77, y, i]), True) for i in range(120)], year=y, vars=WIDE)
    old, new = z.run_all(jobs)
    c, lose, var, plain = Counter(), [], Counter(), []
    for y in jobs:
        hs = jobs[y]["homes"]
        ch = z.changed(hs, old[y], new[y], WIDE, 0.05)
        inc = [b[0] - a[0] for a, b in zip(z.per_home(hs, old[y], "household_net_income"), z.per_home(hs, new[y], "household_net_income"))]
        for h, x in enumerate(hs):
            c["homes"] += 1
            c["donor homes"] += donor(x)
            if h in ch:
                neg = any(p.get(G, 0) < 0 for u in x["units"] for p in u["people"])
                c["moves" + (", donor" if donor(x) else ", NO GIFT")] += 1
                c[("negative gift " if neg else "gift ") + ("loses" if inc[h] < -0.05 else "gains" if inc[h] > 0.05 else "even")] += 1
                for v in ch[h]:
                    var[v] += 1
                if {'capital_gains_tax', 'universal_credit'} & set(ch[h]):
                    plain.append(f"{y} { {v: w for v, w in ch[h].items() if v in ('capital_gains_tax', 'universal_credit', 'personal_allowance', 'child_benefit', 'household_net_income')} } {[{k[:12]: v for k, v in p.items() if k[:2] != 'is'} for u in x['units'] for p in u['people'] if p['age'] > 19]}"[:395])
                if inc[h] < -0.05 or not donor(x):
                    lose.append((inc[h], f"{inc[h]:.2f} {y} { {v: w for v, w in ch[h].items() if v not in ('net_income', 'adjusted_net_income', 'household_net_income')} } {[p for u in x['units'] for p in u['people'] if p['age'] > 19]} {x['units'][0]['at']} {x['at']}"[:390]))
    lose.sort(key=lambda t: t[0])
    pytest.fail(f"MOVES {dict(c)}\nVARS {dict(var)}\n" + "\n".join([t for _, t in lose[:14]] + plain[:8]), pytrace=False)


def test_cases():
    def one(*people, **at):
        return {"units": [{"people": list(people), "at": {"would_claim_child_benefit": True, **at}}], "at": {"region": "LONDON"}}
    a = lambda pay, **k: {"age": 40, "employment_income": pay, **k}
    kid = {"age": 5}
    cases = {
        "110k gift 10k": one(a(110_000, **{G: 10_000})),
        "50/20k with 29/90k married child": one({**a(20_000), "age": 50}, {**a(90_000), "age": 29}, kid, is_married=True),
        "supplied ANI 100k with gift 10k pay 110k": one(a(110_000, adjusted_net_income=100_000, **{G: 10_000})),
        "supplied ANI 60k gift 20k pay 80k plan 2, child": one(a(80_000, adjusted_net_income=60_000, student_loan_plan="PLAN_2", **{G: 20_000}), kid),
        "supplied ANI 60k gift 20k no pay given": one({"age": 40, "adjusted_net_income": 60_000, G: 20_000}),
        "gift 70k pay 60k, dividends 20k": one(a(60_000, dividend_income=20_000, **{G: 70_000})),
        "couple 75k gift 20k, 58k, child": one(a(75_000, **{G: 20_000}), a(58_000), kid, is_married=True),
        "280k gift 30k": one(a(280_000, **{G: 30_000})),
        "MA couple: 0 and 55k gift 6k": one(a(0), a(55_000, **{G: 6_000}), is_married=True),
        "MA couple: 0 and 45k gift 40k": one(a(0), a(45_000, **{G: 40_000}), is_married=True),
        "trust: savings 30k gift 25k": one({"age": 40, "savings_interest_income": 30_000, G: 25_000}),
    }
    jobs = {k: dict(homes=[v], year=2026, vars=WIDE) for k, v in cases.items()}
    old, new = z.run_all(jobs)
    lines = []
    for h, name in enumerate(cases):
        for t, x in (("main", old[name]), ("branch", new[name])):
            lines.append(f"{name} [{t}] " + " ".join(f"{v[:14]}={[round(float(q), 2) for q in z.per_home([cases[name]], x, v)[0]]}" for v in ("adjusted_net_income", "personal_allowance", "income_tax", "CB_HITC", "child_benefit", "marriage_allowance", "student_loan_repayment", "pension_annual_allowance", "household_net_income")))
    pytest.fail("CASES\n" + "\n".join(lines), pytrace=False)


def test_supplied():
    """Adjusted net income given with the gift already off it: the results must be those of the same home without it given."""
    jobs = {}
    for y in range(2015, 2029):
        for i in range(12):
            rng = np.random.default_rng([5, y, i])
            pay, gift, aid = n(rng, 30_000, 180_000), n(rng, 1, 29_000), n(rng, 0, 3_000, 0.5)
            p = {"age": 40, "employment_income": pay, G: gift, "gift_aid": aid, "student_loan_plan": z.pick(rng, "PLAN_1", "PLAN_2", "PLAN_5")}
            at = {"would_claim_child_benefit": True}
            region = {"region": z.pick(rng, *z.REGIONS)}
            for k, q in (("without", p), ("given", {**p, "adjusted_net_income": pay - gift - aid * 1.25})):
                jobs[y, i, k] = dict(homes=[{"units": [{"people": [q, {"age": 5, **({"adjusted_net_income": 0} if k == "given" else {})}], "at": at}], "at": region}], year=y, vars=TAX[:5] + ["net_income", "student_loan_repayment"])
    old, new = z.run_all(jobs)
    c, lines = Counter(), []
    for y, i, k in jobs:
        if k == "given":
            for name, src in (("main", old), ("branch", new)):
                d = z.changed(jobs[y, i, k]["homes"], new[y, i, "without"], src[y, i, k], TAX[:5] + ["net_income", "student_loan_repayment"], 0.6)
                c[name + (" differs" if d else " agrees")] += 1
                if d and name == "branch":
                    lines.append(f"{y} {d[0]} {jobs[y, i, k]['homes'][0]['units'][0]['people'][0]}"[:395])
    pytest.fail(f"SUPPLIED {dict(c)}\n" + "\n".join(lines[:6]), pytrace=False)
