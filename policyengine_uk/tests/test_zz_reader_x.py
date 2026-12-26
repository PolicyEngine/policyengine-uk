"""Throwaway table of made-up homes. Not for merging."""

import pytest

from policyengine_uk import Simulation

OUT = ["income_tax", "gift_aid_charge", "makes_marriage_allowance_election", "capital_gains_tax", "universal_credit", "household_net_income"]


def run(year, people, region="LONDON", married=False, reform=None):
    ppl = {f"p{i}": {k: {year: v} for k, v in p.items()} for i, p in enumerate(people)}
    s = Simulation(situation=dict(people=ppl, benunits={"b": {"members": list(ppl), "is_married": {year: married}}}, households={"h": {"members": list(ppl), "region": {year: region}}}), reform=reform)
    r = []
    for v in OUT:
        if v in s.tax_benefit_system.variables:
            try:
                r.append(f"{v[:12]}={[round(float(x), 2) for x in s.calculate(v, year)]}")
            except Exception as e:  # noqa: BLE001
                r.append(f"{v[:12]}={type(e).__name__}")
    return " ".join(r)


def test_gifts():
    W = lambda w, g=0.0, **k: dict(age=45, employment_income=float(w), gift_aid=float(g), **k)
    rows = [
        ("Scot 13,570 g1000", 2026, [W(13570, 1000)], "SCOTLAND"),
        ("Wales 13,570 g1000", 2026, [W(13570, 1000)], "WALES"),
        ("RAS 15,000 pp2000 g3000", 2026, [W(15000, 3000, personal_pension_contributions=2000.0)], "LONDON"),
        ("RAS Scot 15,000 pp2000 g3000", 2026, [W(15000, 3000, personal_pension_contributions=2000.0)], "SCOTLAND"),
        ("workplace 15,000 pp2000 g3000", 2026, [W(15000, 3000, employee_pension_contributions=2000.0)], "LONDON"),
        ("savings 17,570 g1000", 2026, [dict(age=45, savings_interest_income=17570.0, gift_aid=1000.0)], "LONDON"),
        ("dividends 13,070 g1000", 2026, [dict(age=45, dividend_income=13070.0, gift_aid=1000.0)], "LONDON"),
        ("dividends 15,070 g1000", 2026, [dict(age=45, dividend_income=15070.0, gift_aid=1000.0)], "LONDON"),
        ("negative gift 13,570", 2026, [W(13570, -1000)], "LONDON"),
        ("loss -5,000 g1000", 2026, [dict(age=45, self_employment_income=-5000.0, gift_aid=1000.0)], "LONDON"),
        ("gains 13,000 g1000 ", 2026, [W(12570, 1000, capital_gains=3500.0)], "LONDON"),
        ("2018 11,850 g1000", 2018, [W(11850, 1000)], "LONDON"),
        ("2018 Scot 12,850 g1000", 2018, [W(12850, 1000)], "SCOTLAND"),
    ]
    t = [f"{n}: {run(y, p, r)}" for n, y, p, r in rows]
    t.append("couple 5,000 & 13,000 g1000 by earner: " + run(2026, [W(5000), W(13000, 1000)], married=True))
    t.append("couple 5,000 & 30,000 g1000 by earner: " + run(2026, [W(5000), W(30000, 1000)], married=True))
    t.append("couple 5,000 g1000 & 30,000: " + run(2026, [W(5000, 1000), W(30000)], married=True))
    t.append("couple 12,000 g1000 & 30,000: " + run(2026, [W(12000, 1000), W(30000)], married=True))
    pytest.fail("\n".join(t), pytrace=False)


def law(cash, wages):
    """2015-16: ITA s. 8 rates on the grossed-up dividend, less the credit."""
    gross = cash * 10 / 9
    pa = max(0, 10600 - max(0, wages + gross - 100000) / 2)
    tw = max(0, wages - pa)
    td = gross - max(0, pa - wages)
    band = lambda a, b, lo, hi: max(0, min(b, hi) - max(a, lo))
    wt = 0.2 * band(0, tw, 0, 31785) + 0.4 * band(0, tw, 31785, 150000) + 0.45 * band(0, tw, 150000, 1e9)
    d = 0.1 * band(tw, tw + td, 0, 31785) + 0.325 * band(tw, tw + td, 31785, 150000) + 0.375 * band(tw, tw + td, 150000, 1e9)
    return wt + d - 0.1 * td


def test_dividends_2015():
    t = []
    for cash, wages in [(1800, 20000), (4500, 20000), (9000, 0), (9000, 20000), (18000, 20000), (27000, 30000), (45000, 20000), (90000, 0), (9000, 60000)]:
        row = [f"cash {cash} wages {wages}: law tax {law(cash, wages):.2f}, cash kept before NI {cash + wages - law(cash, wages):.2f}"]
        for how, d in (("gross", cash * 10 / 9), ("cash", float(cash))):
            y = 2015
            s = Simulation(situation=dict(people={"p": {"age": {y: 45}, "employment_income": {y: float(wages)}, "dividend_income": {y: d}}}, benunits={"b": {"members": ["p"], "would_claim_uc": {y: False}}}, households={"h": {"members": ["p"], "region": {y: "LONDON"}, "would_evade_tv_licence_fee": {y: True}}}))
            row.append(f"entered {how}: tax {float(s.calculate('income_tax', y)[0]):.2f}, hbai net + NI {float(s.calculate('hbai_household_net_income', y)[0] + s.calculate('national_insurance', y)[0]):.2f}")
        t.append(" | ".join(row))
    pytest.fail("\n".join(t), pytrace=False)
