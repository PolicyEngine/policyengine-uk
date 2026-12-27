"""Throwaway: drawn households."""

import numpy as np

KEYS = "ENWS"


def m(g, a, b, d=2):
    return float(round(g.uniform(a, b), d))


LIMITS = [12_570, 11_310, 13_830, 37_700, 49_010, 50_270, 60_000, 80_000, 100_000, 125_140, 35_000, 17_570, 15_397, 16_537]


def contributor(g):
    k = g.integers(0, 8)
    pay = [m(g, 0, 13_500), m(g, 12_000, 18_000), m(g, 18_000, 50_000), m(g, 45_000, 65_000), m(g, 60_000, 95_000), m(g, 95_000, 170_000),
           float(g.choice(LIMITS)), float(g.choice(LIMITS)) + float(g.choice([-1, -0.01, 0.01, 1, 500, 1_000]))][k]
    c = g.integers(0, 6)
    paid = [pay * 0.05, m(g, 0, 1_500), pay * g.uniform(0, 1), pay, max(0, pay - float(g.choice([12_570, 11_310, 13_830, 9_000]))), pay * g.uniform(0.6, 1)][c]
    p = {"employment_income": pay, "employee_pension_contributions": round(min(pay, paid), 2)}
    if g.random() < 0.35:
        p["personal_pension_contributions"] = float(g.choice([m(g, 20, 2_000), m(g, 500, 15_000), 1_000, 3_600]))
    if g.random() < 0.3:
        p["savings_interest_income"] = float(g.choice([m(g, 1, 1_500), m(g, 500, 8_000), m(g, 0, 50_000), 1_000, 5_000]))
    if g.random() < 0.3:
        p["dividend_income"] = float(g.choice([m(g, 1, 900), m(g, 400, 20_000), m(g, 0, 70_000), 500]))
    if g.random() < 0.2:
        p["property_income"] = m(g, 0, 25_000)
        if g.random() < 0.6:
            p["property_finance_costs"] = m(g, 0, 9_000)
    if g.random() < 0.15:
        p["self_employment_income"] = float(g.choice([m(g, -20_000, 0), m(g, 0, 15_000)]))
    if g.random() < 0.2:
        p["gift_aid"] = float(g.choice([m(g, 5, 500), m(g, 200, 6_000)]))
    if g.random() < 0.06:
        p["blind_persons_allowance"] = 3_130.0
    if g.random() < 0.1:
        p["other_tax_credits"] = float(g.choice([m(g, 10, 400), m(g, 100, 9_000)]))
        if g.random() < 0.6:
            p["community_investment_tax_relief"] = round(p["other_tax_credits"] * float(g.choice([1, 0.5, 1.5])), 2)
    if g.random() < 0.15:
        p["unused_pension_annual_allowance"] = float(g.choice([10_000, 60_000, 120_000]))
    return p


def spouse(g):
    k = g.integers(0, 6)
    if k == 5:
        return contributor(g)
    p = {"employment_income": [0.0, m(g, 0, 12_570), m(g, 12_000, 16_000), m(g, 15_000, 50_000), m(g, 30_000, 90_000)][k]}
    if g.random() < 0.2:
        p["dividend_income"] = m(g, 0, 15_000)
    if g.random() < 0.2:
        p["savings_interest_income"] = m(g, 0, 9_000)
    return p


def family(g, couple):
    who = [contributor(g)] + ([spouse(g)] if couple else [])
    x = g.random()
    if x < 0.12:  # pensioners still at work; a few with a spouse born before 1935
        for p in who:
            p.update(age=int(g.integers(66, 75)), state_pension=m(g, 0, 13_000))
        if couple and g.random() < 0.4:
            who[1]["age"] = 95
            who[0]["married_couples_allowance"] = float(g.choice([4_360, 11_270]))
    elif x < 0.4:
        who += [{"age": int(g.integers(0, 16))} for _ in range(int(g.integers(1, 4)))]
    return who


def wide(year, homes, seed):
    g = np.random.default_rng([seed, year, 314])
    out = []
    for _ in range(homes):
        fams = [family(g, g.random() < 0.5)]
        if g.random() < 0.15:
            fams.append([contributor(g) | {"age": 22}])
        out.append((KEYS[g.integers(0, 4)], fams))
    return out


def elections(year, homes, seed):
    """Couples whose contributor's relief brings the election about."""
    g = np.random.default_rng([seed, year, 2718])
    out = []
    for _ in range(homes):
        pay = m(g, 25_000, 70_000)
        a = {"employment_income": pay, "employee_pension_contributions": round(max(0, pay - m(g, 0, 16_000)), 2)}
        if g.random() < 0.7:
            a["personal_pension_contributions"] = m(g, 100, 12_000)
        if g.random() < 0.6:
            a["savings_interest_income"] = m(g, 1, float(g.choice([1_500, 12_000, 30_000])))
        if g.random() < 0.5:
            a["dividend_income"] = m(g, 1, float(g.choice([600, 12_000, 35_000])))
        if g.random() < 0.2:
            a["property_income"] = m(g, 0, 12_000)
        if g.random() < 0.2:
            a["gift_aid"] = m(g, 5, 3_000)
        b = {"employment_income": m(g, 11_000, 50_000)}
        if g.random() < 0.2:
            b["employee_pension_contributions"] = m(g, 0, 11_000)
        out.append((KEYS[g.integers(0, 4)], [[a, b]]))
    return out


def flat(homes):
    return [p for _, fs in homes for fam in fs for p in fam]
