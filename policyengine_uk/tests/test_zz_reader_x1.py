"""Throwaway for #3615: a gift of shares must act as lower pay does for income tax (ITA 2007 ss. 23, 431), and who moves from the old files."""
import copy
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent / "zz_x1"))
import zz_lib as z

TAX = ["income_tax", "CB_HITC", "personal_allowance", "adjusted_net_income", "child_benefit", "marriage_allowance", "tax_free_childcare_meets_income_requirements", "extended_childcare_entitlement_meets_income_requirements"]
WIDE = TAX + ["net_income", "universal_credit", "pension_credit", "housing_benefit", "council_tax_benefit", "child_tax_credit", "tax_free_childcare", "student_loan_repayment", "capital_gains_tax", "pension_annual_allowance", "personal_pension_contributions_tax", "maintenance_loan", "household_net_income", "is_higher_earner"]


def adult(rng, mixed):
    N = z.pick(rng, z.money(rng, 0, 20_000), z.money(rng, 20_000, 70_000), z.money(rng, 50_000, 140_000), z.money(rng, 100_000, 300_000))
    g = z.pick(rng, 0.0, z.money(rng, 0, 5_000), z.money(rng, 0, 30_000), z.money(rng, 0, 1.3 * N + 1), round(max(0.0, N - z.pick(rng, 50_000, 60_000, 100_000, 100_002)), 2))
    d = {"age": int(rng.integers(22, 60)), "employment_income": N, "charitable_investment_gifts": g}
    left = max(0.0, N - g)
    if rng.random() < 0.2:
        d["gift_aid"] = z.money(rng, 0, 3_000)
    if rng.random() < 0.2:
        d["employee_pension_contributions"] = round(min(left, 9_000) * float(rng.random()), 2)
    elif rng.random() < 0.2:
        d["personal_pension_contributions"] = z.money(rng, 0, 3_600)
    if mixed:
        d["savings_interest_income"] = z.money(rng, 0, 20_000, 0.3)
        d["dividend_income"] = z.money(rng, 0, 40_000, 0.3)
    return d


def homes(rng, n, mixed, y):
    out = []
    for _ in range(n):
        ps = [z.clean(adult(rng, mixed))]
        two = rng.random() < 0.6
        if two:
            ps.append(z.clean(adult(rng, mixed)))
        kids = int(rng.integers(0, 3))
        for _k in range(kids):
            ps.append({"age": int(rng.integers(0, 15))})
        at = {"is_married": bool(two and rng.random() < 0.6), "would_claim_child_benefit": True, "child_benefit_opts_out": bool(rng.random() < 0.3)}
        out.append({"units": [{"people": ps, "at": at}], "at": {"region": z.pick(rng, *z.REGIONS)}})
    return out


def as_pay(hs):
    hs = copy.deepcopy(hs)
    for home in hs:
        for p in home["units"][0]["people"]:
            g = p.pop("charitable_investment_gifts", 0.0)
            if g:
                p["employment_income"] = round(max(0.0, p.get("employment_income", 0.0) - g), 2)
    return hs


def wide(rng, n, y):
    out = []
    for _ in range(n):
        units = []
        for _u in range(1 if rng.random() < 0.75 else 2):
            two = rng.random() < 0.6
            old = rng.random() < 0.2
            ps = []
            for _i in range(1 + two):
                p = adult(rng, rng.random() < 0.6)
                if rng.random() < 0.55:
                    p.pop("charitable_investment_gifts")
                if old:
                    p["age"] = int(rng.integers(66, 80))
                    p["state_pension"] = z.money(rng, 5_000, 12_000)
                if rng.random() < 0.15:
                    p["self_employment_income"] = z.pick(rng, z.money(rng, 0, 40_000), -z.money(rng, 0, 9_000))
                if rng.random() < 0.1:
                    p["trading_loss"] = z.money(rng, 0, 20_000)
                if rng.random() < 0.15:
                    p["property_income"] = z.money(rng, 0, 20_000)
                    p["property_finance_costs"] = z.money(rng, 0, 9_000)
                if rng.random() < 0.15:
                    p["capital_gains"] = z.money(rng, 0, 60_000)
                if rng.random() < 0.2:
                    p["student_loan_plan"] = z.pick(rng, "PLAN_1", "PLAN_2", "PLAN_5")
                if rng.random() < 0.05:
                    p["charitable_investment_gifts"] = -z.money(rng, 0, 5_000)
                ps.append(z.clean(p))
            if not old:
                for _k in range(int(rng.integers(0, 3))):
                    k = {"age": int(rng.integers(0, 17))}
                    if rng.random() < 0.15:
                        k["dividend_income"] = z.money(rng, 0, 120_000)
                    ps.append(z.clean(k))
            units.append({"people": ps, "at": {"is_married": bool(two and rng.random() < 0.6), "would_claim_child_benefit": True, "child_benefit_opts_out": bool(rng.random() < 0.3), "would_claim_uc": bool(rng.random() < 0.6)}})
        home = {"region": z.pick(rng, *z.REGIONS)}
        if rng.random() < 0.3:
            home["rent"] = z.money(rng, 3_000, 15_000)
        out.append({"units": units, "at": home})
    return out


def test_table():
    jobs = {}
    years = [2015, 2016, 2018, 2020, 2022, 2023, 2024, 2025, 2026, 2027, 2030]
    for y in years:
        for mixed in (False, True):
            hs = homes(np.random.default_rng(y + 50 * mixed), 150, mixed, y)
            jobs[y, mixed, "gift"] = dict(homes=hs, year=y, vars=TAX)
            jobs[y, mixed, "pay"] = dict(homes=as_pay(hs), year=y, vars=TAX)
    for y in range(2015, 2032):
        jobs[y, "wide"] = dict(homes=wide(np.random.default_rng(3615 + y), 200, y), year=y, vars=WIDE)
    old, new = z.run_all(jobs)
    lines = []
    for y in years:
        for mixed in (False, True):
            hs = jobs[y, mixed, "gift"]["homes"]
            a, b, o = new[y, mixed, "gift"], new[y, mixed, "pay"], old[y, mixed, "gift"]
            vs = TAX if not mixed else ["adjusted_net_income", "personal_allowance", "CB_HITC", "child_benefit"]
            ch, cho = z.changed(hs, b, a, vs, 0.03), z.changed(hs, b, o, vs, 0.03)
            up = 0
            if mixed:
                up = sum(sum(x) > sum(w) + 0.03 for x, w in zip(z.per_home(hs, a, "income_tax"), z.per_home(hs, b, "income_tax")))
            lines.append(f"{y} {'mixed' if mixed else 'pay only'}: {len(hs)} homes; gift differs from lower pay: new {len(ch)} old {len(cho)}; mixed homes paying more tax than with lower pay {up}")
            for h in list(ch)[:1]:
                lines.append(f"   DIFF {ch[h]} {hs[h]}"[:395])
    for y in range(2015, 2032):
        hs = jobs[y, "wide"]["homes"]
        ch = z.changed(hs, old[y, "wide"], new[y, "wide"], WIDE)
        k, odd = Counter(), []
        for h, c in ch.items():
            ps = [p for u in hs[h]["units"] for p in u["people"]]
            gift = any(p.get("charitable_investment_gifts") for p in ps)
            kid = any(p["age"] < 17 and p.get("dividend_income", 0) > 49_000 for p in ps)
            net = c.get("household_net_income")
            s = "0" if not net else "gain" if net[1][0] > net[0][0] else "lose"
            k[("gift" if gift else "") + ("kid" if kid else "") + ":" + s] += 1
            if s == "lose" or not (gift or kid) and list(c) != ["is_higher_earner"]:
                odd.append((h, c, ps))
        lines.append(f"{y} wide {len(hs)} moves {len(ch)} {dict(k)} vars {dict(Counter(v for c in ch.values() for v in c))}"[:395])
        lines += [f"   ODD {o}"[:395] for o in odd[:1]]
    pytest.fail("\n".join(lines), pytrace=False)
