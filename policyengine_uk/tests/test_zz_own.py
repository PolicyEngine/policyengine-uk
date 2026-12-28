"""Throwaway: made-up contributors against zz_own_law."""
import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.zz_own_law import law

PAY = "low_earners_pension_payment"
NATIONS = ["LONDON", "NORTHERN_IRELAND", "WALES", "SCOTLAND"]
TOTALS = ["net_income", "net_income_before_trade_loss_relief", "adjusted_net_income"]


def money(g, a, b):
    return float(np.round(g.uniform(a, b), 2))


def person(g, saves):
    low, high = [(1_000, 12_570), (12_570, 14_500), (14_500, 50_270), (50_270, 62_000), (62_000, 99_000), (99_000, 135_000)][g.choice(6, p=[0.27, 0.23, 0.17, 0.15, 0.08, 0.1])]
    wage = money(g, low, high)
    a = {"age": int(g.integers(25, 61)), "employment_income": wage}
    if saves:
        share = g.choice([0.04, 0.09, 0.35, 0.8, 1.0], p=[0.35, 0.25, 0.15, 0.15, 0.1])
        a["employee_pension_contributions"] = min(float(np.round(wage * share * g.uniform(0.7, 1), 2)), 45_000.0)
    for name, chance, top in (("savings_interest_income", 0.35, 9_000), ("dividend_income", 0.25, 12_000), ("property_income", 0.12, 15_000), ("self_employment_income", 0.08, 14_000), ("gift_aid", 0.1, 2_000)):
        if g.random() < chance:
            a[name] = money(g, 5, top if g.random() < 0.6 else top / 10)
    if g.random() < 0.2:
        a["personal_pension_contributions"] = float(np.round(min(14_000, wage - a.get("employee_pension_contributions", 0)) * g.uniform(0.02, 0.9), 2))
    if g.random() < 0.1:
        a["other_tax_credits"] = money(g, 10, 2_500)
        if g.random() < 0.7:
            a["community_investment_tax_relief"] = a["other_tax_credits"] if g.random() < 0.5 else float(np.round(a["other_tax_credits"] / 2, 2))
    return a


def draw(year, count, seed):
    g = np.random.default_rng([seed, year])
    homes, savers = [], 0
    while savers < count:
        kind = g.choice(3, p=[0.45, 0.3, 0.25])
        adults = [person(g, True)] + ([person(g, g.random() < 0.5)] if kind else [])
        savers += sum("employee_pension_contributions" in a for a in adults)
        children = [{"age": int(g.integers(1, 15))} for _ in range(int(g.integers(1, 4)))] if kind == 2 else []
        homes.append((NATIONS[int(g.choice(4, p=[0.4, 0.2, 0.15, 0.25]))], adults, children))
    return homes


def build(year, homes, entries=None):
    people, units, houses, k = {}, {}, {}, 0
    used = sorted({n for _, a, c in homes for p in a + c for n in p})
    for h, (region, adults, children) in enumerate(homes):
        names = []
        for p in adults + children:
            name = f"p{k}"
            people[name] = {n: {year: p.get(n, 0)} for n in used}
            for n, v in (entries or {}).items():
                people[name][n] = {year: float(v[k])}
            names.append(name)
            k += 1
        units[f"b{h}"] = {"members": names, "is_married": {year: len(adults) == 2}}
        houses[f"h{h}"] = {"members": names, "region": {year: region}}
    return Simulation(situation={"people": people, "benunits": units, "households": houses})


def facts(sim, year, homes):
    v = lambda name: np.asarray(sim.calculate(name, year), dtype=float)
    get = {n: v(n) for n in ("taxable_employment_income", "employment_income", "taxable_self_employment_income", "taxable_property_income", "taxable_savings_interest_income", "taxable_dividend_income", "taxable_pension_income", "taxable_social_security_income", "taxable_miscellaneous_income", "marriage_allowance_relinquished", "employee_pension_contributions", "personal_pension_contributions", "gift_aid", "other_tax_credits", "community_investment_tax_relief", "pension_annual_allowance_chargeable_amount", "net_income")}
    benefit = np.asarray(sim.calculate("child_benefit", year), dtype=float)
    scot = None
    if year > 2026:
        s = sim.tax_benefit_system.parameters(f"{year}-06-01").gov.hmrc.income_tax.rates.scotland.rates
        scot = [(float(t), float(r)) for t, r in zip(s.thresholds, s.rates) if t < 1e6]
    out, k, notes = [], 0, set()
    for h, (region, adults, children) in enumerate(homes):
        rows = []
        for i in range(k, k + len(adults)):
            g = {n: float(x[i]) for n, x in get.items()}
            other = g["taxable_employment_income"] + g["taxable_self_employment_income"] + g["taxable_miscellaneous_income"] + g["taxable_pension_income"] + g["taxable_social_security_income"]
            split = year >= 2027 and region != "SCOTLAND"
            f = dict(n=other + (0 if split else g["taxable_property_income"]), p=g["taxable_property_income"] if split else 0.0, s=g["taxable_savings_interest_income"], d=g["taxable_dividend_income"], c=g["employee_pension_contributions"], ras=g["personal_pension_contributions"], gift=g["gift_aid"] * 1.25, cit=min(g["community_investment_tax_relief"], g["other_tax_credits"]), gave=g["marriage_allowance_relinquished"], excess=g["pension_annual_allowance_chargeable_amount"], benefit=float(benefit[h]))
            f["other"] = g["other_tax_credits"] - f["cit"]
            if abs(f["n"] + f["p"] + f["s"] + f["d"] - g["net_income"]) > 0.05:
                notes.add("net income differs")
            if abs(g["taxable_employment_income"] - g["employment_income"]) > 0.02:
                notes.add("wages differ")
            f["ani"] = f["n"] + f["p"] + f["s"] + f["d"] - f["c"] - f["ras"] - f["gift"]
            rows.append(f)
        for i, f in enumerate(rows):
            mate = rows[1 - i] if len(rows) == 2 else None
            f["received"] = mate["gave"] if mate else 0.0
            f["partner_ani"] = mate["ani"] if mate else 0.0
        for f in rows:
            f = {n: x for n, x in f.items() if n != "ani"}
            out.append((region, f, law(year, region, scot, **f)))
        out += [(region, None, 0.0)] * len(children)
        k += len(adults) + len(children)
    return out, notes


def tell(label, pay, rows):
    due = np.array([r[2] for r in rows])
    saver = np.array([bool(r[1] and r[1]["c"] > 0) for r in rows])
    miss = np.abs(pay - due)
    head = f"{label}: contributors {saver.sum()} due {(due > 0.02).sum()} paid {(pay > 0).sum()} nearer {(miss < due - 0.06).sum()} further {(miss > due + 0.06).sum()} above {(pay > due + 0.06).sum()} below {(pay < due - 0.06).sum()} most below {(due - pay).max():.2f} others paid {(pay[~saver] > 0).sum()} top {pay.max():.2f}"
    return head, due


@pytest.mark.parametrize("year", [2024, 2025, 2026, 2028])
def test_own(year):
    homes = draw(year, 500, 37)
    sim = build(year, homes)
    pay = np.asarray(sim.calculate(PAY, year), dtype=float)
    rows, notes = facts(sim, year, homes)
    head, due = tell(f"@{year} facts", pay, rows)
    out = [head + f" {sorted(notes)}"]
    odd = np.flatnonzero(np.abs(pay - due) > 0.06)
    odd = odd[np.argsort(-(pay - due)[odd])]
    for i in odd[:6]:
        out.append(f"  ODD {rows[i][0]} pay {pay[i]:.2f} law {due[i]:.2f} " + str({k: round(x, 2) for k, x in rows[i][1].items() if x}))
    # Income totals entered for everyone, over the first 250 contributors.
    n = saver = 0
    for n, h in enumerate(homes):
        saver += sum("employee_pension_contributions" in a for a in h[1])
        if saver >= 250:
            break
    some = homes[: n + 1]
    size = sum(len(a) + len(c) for _, a, c in some)
    held = {t: np.asarray(sim.calculate(t, year), dtype=float)[:size] for t in TOTALS}
    c = np.array([r[1]["c"] if r[1] else 0.0 for r in rows[:size]])
    g = np.random.default_rng([5, year])
    kinds = {"right": lambda v: v, "after net pay": lambda v: v - c, "half": lambda v: v / 2, "x1.3": lambda v: v * 1.3, "-£90": lambda v: np.maximum(v - 90, 0), "one in two wrong": lambda v: np.where(g.random(size) < 0.5, v * 0.8, v)}
    for t in TOTALS:
        for kind, change in kinds.items():
            got = np.asarray(build(year, some, {t: change(held[t])}).calculate(PAY, year), dtype=float)
            line, _ = tell(f"{t} {kind}", got, rows[:size])
            out.append(line + f"; kept {((got > 0) & (np.abs(got - pay[:size]) < 0.06)).sum()} of {(pay[:size] > 0).sum()}")
    raise AssertionError("\n".join(out))
