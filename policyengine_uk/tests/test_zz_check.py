"""A look at drawn homes: income tax by hand, twins across nations, and digests."""
import hashlib
import random
import traceback

import numpy as np
import pytest

from policyengine_uk import Simulation

NATIONS = ["SCOTLAND", "NORTH_EAST", "WALES", "NORTHERN_IRELAND"]
PA = {2015: 10_600, 2016: 11_000}
LIMIT = {2015: 31_785, 2016: 32_000}
N = {2015: 75, 2016: 95, 2017: 25, 2018: 12, 2021: 10, 2024: 12, 2026: 10, 2027: 10}
VARS = """income_tax earned_income_tax property_income_tax savings_income_tax dividend_income_tax
personal_pension_contributions_tax carers_allowance_earnings esa_exempt_work_earnings
pension_credit_self_employment_deductions council_tax_reduction_scotland_self_employment_deductions
council_tax_reduction_working_age_person_earned_income marriage_allowance_appropriate_percentage
marriage_allowance uc_income_tax_on_earnings uc_income_tax_on_trade universal_credit pension_credit
income_support_applicable_income housing_benefit_applicable_income""".split()


def money(r, y):
    """One adult's incomes, most of them set so that a total meets a limit."""
    pa = {2015: 10_600, 2016: 11_000, 2017: 11_500, 2018: 11_850, 2021: 12_570, 2024: 12_570, 2026: 12_570, 2027: 12_570}[y]
    lim = {2015: 31_785, 2016: 32_000, 2017: 33_500, 2018: 34_500}.get(y, 37_700)
    target = pa + r.choice([31_500, lim, lim, lim, 5_000, 31_650, 150_000, 100_000 - pa, 0]) + r.choice([-0.01, 0, 0.01, 0, -1, 1, 250.55])
    if r.random() < 0.3:
        target = round(r.uniform(0, 210_000 if r.random() < 0.3 else 60_000), 2)
    p = {}
    kinds = r.sample(["self_employment_income", "private_pension_income", "property_income", "savings_interest_income", "dividend_income"], r.choice([0, 0, 1, 1, 2, 3]))
    left = target
    for k in kinds:
        part = round(left * r.choice([0.05, 0.2, 0.35, 0.6]), 2)
        p[k] = part
        left = round(left - part, 2)
    p["employment_income"] = max(0, left)
    if r.random() < 0.15:
        p[r.choice(["self_employment_income", "property_income", "savings_interest_income"])] = 0
    if r.random() < 0.2:
        p["gift_aid"] = 4 * r.randrange(5, 700)
    earn = p["employment_income"] + max(0, p.get("self_employment_income", 0))
    if r.random() < 0.35 and earn > 4_000:
        p["personal_pension_contributions"] = round(r.uniform(0.02, 0.6) * min(earn, 45_000), 0)
    if r.random() < 0.2 and p["employment_income"] > 8_000 and earn < 100_000:
        p["employer_pension_contributions"] = r.randrange(30_000, 75_000, 250)
    if r.random() < 0.15 and p["employment_income"] > 20_000:
        p["employee_pension_contributions"] = r.randrange(200, 6_000, 100)
    if r.random() < 0.06:
        p["is_blind"] = True
    if r.random() < 0.06:
        p[r.choice(["self_employment_income", "property_income"])] = -round(r.uniform(1, 9_000), 2)
    return p


def design(r, y):
    home = {"families": [], "rent": r.choice([0, 0, 0, 9_000])}
    for _ in range(r.choice([1, 1, 1, 2])):
        adults = [{"age": r.choice([24, 35, 45, 59, 72]), **money(r, y)}]
        if r.random() < 0.45:
            other = {"age": 40, **(money(r, y) if r.random() < 0.6 else {"employment_income": r.choice([0, 3_000, 10_900])})}
            adults.append(other)
        claim = len(adults) == 2 and r.random() < 0.5
        for a in adults:
            a["would_claim_marriage_allowance"] = claim
            a["is_carer_for_benefits"] = r.random() < 0.1
        kids = [{"age": r.randrange(0, 15)} for _ in range(r.choice([0, 0, 0, 1, 2, 4]))]
        home["families"].append((adults, kids, {"would_claim_uc": r.random() < 0.7, "is_married": len(adults) == 2}))
    return home


def build(designs, y, nations):
    s = {"people": {}, "benunits": {}, "households": {}}
    order, units = [], []
    for n in nations:
        for i, d in enumerate(designs):
            members = []
            for f, (adults, kids, unit) in enumerate(d["families"]):
                names = []
                for a, x in enumerate(adults + kids):
                    name = f"{n}_{i}_{f}_{a}"
                    x = dict(x)
                    if y == 2015:
                        x["pension_input_share_before_9_july_2015"] = 0
                    s["people"][name] = {k: {y: v} for k, v in x.items()}
                    names.append(name)
                    order.append((n, i, f, a, a < len(adults)))
                s["benunits"][f"u{n}_{i}_{f}"] = {"members": names, **{k: {y: v} for k, v in unit.items()}}
                members += names
            home = {"region": n, "tenure_type": "RENT_FROM_COUNCIL" if d["rent"] else "OWNED_OUTRIGHT", "rent": d["rent"]}
            s["households"][f"h{n}_{i}"] = {"members": members, **{k: {y: v} for k, v in home.items()}}
    return s, order


# ---- the law of 2015-16 and 2016-17, in pence
def seg(lo, hi, a, b):
    return np.maximum(0, np.minimum(hi, b) - np.maximum(lo, a))


def scale(lo, hi, L, H, rates):
    return rates[0] * seg(lo, hi, 0, L) + rates[1] * seg(lo, hi, L, H) + rates[2] * seg(lo, hi, H, 1e15)


def law(p, y):
    """Income tax of one person, by ITA 2007 s. 23 and FA 2004 ss. 192 and 227; None where the sum doesn't cover it."""
    g = lambda k: p.get(k, 0)
    if p["would_claim_marriage_allowance"] or min(g("self_employment_income"), g("property_income")) < 0:
        return None
    if y == 2015 and g("dividend_income"):
        return None
    # The property and trading allowances began in 2017-18.
    ns = g("employment_income") + g("self_employment_income") + g("property_income") + g("private_pension_income")
    if p["age"] >= 65:
        pass
    net_pay = g("employee_pension_contributions")
    C = g("personal_pension_contributions")
    earn = g("employment_income") + g("self_employment_income")
    if C + net_pay > max(earn, 3_600) or p["age"] >= 75:
        return None
    ns -= net_pay
    sv, dv, gift = g("savings_interest_income"), g("dividend_income"), g("gift_aid") / 0.8
    total = ns + sv + dv
    A = max(0, np.ceil(round(PA[y] - max(0, total - gift - C - 100_000) / 2, 6))) if total - gift - C > 100_000 else PA[y]
    if g("is_blind"):
        A += 2_290
    A = min(A, total)
    L, H = LIMIT[y] + gift, 150_000 + gift
    crit = {0.0, sv, A}
    for t in (0, 5_000, L, L + C, H, H + C):
        for e in (-0.01, 0, 0.01, 0.02):
            crit |= {t + e - (ns - A), sv - t + e, t + e, A - dv + e, A - (ns - t) + e, sv - 500 + e, sv - 1_000 + e, sv - 500 - max(0, total - A - t) + e, sv - max(0, total - A - t) + e}
    s = np.unique(np.clip(np.concatenate([np.array(sorted(crit)), np.linspace(0, min(A, sv), 400)]), 0, min(A, sv)))
    v = np.unique(np.clip(np.concatenate([np.array(sorted(crit | {total - A - L, dv - 5_000, dv - (total - A - L), dv - 5_000 - (total - A - L), dv - max(0, total - A - L - C), dv - 5_000 - max(0, total - A - L - C)})), np.linspace(0, min(A, dv), 400)]), 0, min(A, dv)))
    S, V = np.meshgrid(s, v)
    R = A - S - V
    ok = (R <= ns + 1e-9) & (R >= -1e-9)
    n0, s0, d0 = ns - R, sv - S, dv - V
    top = n0 + s0 + d0

    def bill(L, H):
        start = np.minimum(s0, np.maximum(0, 5_000 - n0))
        psa = 0 if y < 2016 else np.where(top > H + 1e-6, 0, np.where(top > L + 1e-6, 500, 1_000))
        nil = np.minimum(s0 - start, psa)
        a = n0 + start + nil
        t = scale(0, n0, L, H, (0.2, 0.4, 0.45)) + scale(a, n0 + s0, L, H, (0.2, 0.4, 0.45))
        free = np.minimum(d0, 5_000)
        t = t + scale(n0 + s0 + free, top, L, H, (0.075, 0.325, 0.381))
        above = (n0 > L + 1e-6) | ((n0 + s0 > L + 1e-6) & (a < n0 + s0 - 1e-6))
        return t, above

    _, above = bill(L, H)
    up = C * above
    t, _ = bill(L + up, H + up)
    excess = max(0, C + net_pay + g("employer_pension_contributions") - 40_000)
    if excess:
        # threshold and adjusted income stay below £110,000 and £150,000 here
        if total > 90_000:
            return None
    r = total - A
    t = t + scale(r, r + excess, L + up, H + up, (0.2, 0.4, 0.45))
    t = np.where(ok, t, np.inf)
    # The provider reclaims 20% of C, which the model takes off the person's tax.
    return float(t.min()) - 0.2 * C


def digest(x):
    return hashlib.sha1(np.asarray(x, dtype=np.float32).tobytes()).hexdigest()[:6]


def values(sim, name, y):
    x = np.asarray(sim.calculate(name, y, map_to="person"), dtype=np.float64)
    return x


def test_homes():
    out = []
    for y, n in N.items():
        r = random.Random(7_000 + y)
        designs = [design(r, y) for _ in range(n)]
        s, order = build(designs, y, NATIONS)
        sim = Simulation(situation=s)
        got = {v: values(sim, v, y) for v in VARS + ["household_net_income"]}
        size = len(order) // 4
        part = lambda v, k: got[v][k * size : (k + 1) * size]
        out.append(f"Y {y} homes {4 * n} two-family {4 * sum(len(d['families']) == 2 for d in designs)} finite {all(np.isfinite(x).all() for x in got.values())} D " + " ".join(NATIONS[k][:2] + ":" + digest(np.concatenate([part(v, k) for v in got])) for k in range(4)))
        if y > 2016:
            continue
        for v in VARS:
            gap = part(v, 0) - part(v, 1)
            j = int(np.argmax(abs(gap)))
            if abs(gap[j]) > 0.02:
                out.append(f"T {y} {v} differ {int((abs(gap) > 0.02).sum())} worst {gap[j]:.2f} at {order[j]}")
        cells, off = [], []
        for j in range(size):
            _, i, f, a, adult = order[j]
            if not adult:
                continue
            p = designs[i]["families"][f][0][a]
            due = law(p, y)
            sc, en = part("income_tax", 0)[j], part("income_tax", 1)[j]
            mark = "-" if due is None else f"{due:.2f}"
            cells.append(f"{i}.{f}.{a}={sc:.2f}|{en:.2f}|{mark}|{part('personal_pension_contributions_tax', 0)[j]:.0f}")
            if due is not None and abs(en - due) > 0.06:
                off.append(f"O {y} {i}.{f}.{a} sc {sc:.2f} en {en:.2f} law {due:.2f} { {k: v for k, v in p.items() if v} }")
        out += off[:12]
        homes = {}
        for j in range(size):
            homes[order[j][1]] = f"{order[j][1]}:{part('household_net_income', 0)[j]:.2f}"
        for tag, xs in (("C", cells), ("H", list(homes.values()))):
            line = ""
            for x in xs:
                if len(line) + len(x) > 370:
                    out.append(f"{tag} {y} {line}")
                    line = ""
                line += x + " "
            out.append(f"{tag} {y} {line}")
    pytest.fail("\n".join(["x"] * 3 + out), pytrace=False)
