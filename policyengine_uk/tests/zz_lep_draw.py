"""Throwaway: drawn homes, and the facts the law sheet needs."""

import numpy as np

from policyengine_uk import Simulation
from policyengine_uk.tests.zz_lep_law import KEYS, params, payment

REGIONS = {"E": "SOUTH_EAST", "N": "NORTHERN_IRELAND", "W": "WALES", "S": "SCOTLAND"}
PAY = "low_earners_pension_payment"


def r(g, a, b):
    return float(np.round(g.uniform(a, b), 2))


def adult(g, payer, age):
    band = g.choice(8, p=[0.24, 0.2, 0.12, 0.14, 0.1, 0.08, 0.06, 0.06])
    lo, hi = [(1_000, 12_570), (12_570, 16_000), (16_000, 30_000), (30_000, 52_000), (50_000, 62_000), (62_000, 101_000), (100_000, 126_000), (125_000, 200_000)][band]
    w = r(g, lo, hi)
    if g.random() < 0.15:
        w = float(np.round(w, -3))
    a = {"age": age, "employment_income": w}
    if payer:
        how = g.integers(0, 7)
        c = [w * 0.05, w * 0.08, 600.0, w * g.uniform(0, 1), max(0, w - r(g, 0, 14_000)), max(0, w - 12_570), w][how]
        a["employee_pension_contributions"] = float(np.round(min(c, w), 2))
    def maybe(q, name, *spans):
        if g.random() < q:
            s = spans[g.integers(0, len(spans))]
            a[name] = r(g, *s) if isinstance(s, tuple) else float(s)
    maybe(0.3, "personal_pension_contributions", (10, 3_600), (1_000, 14_000), 2_880, 3_600)
    maybe(0.35, "savings_interest_income", (1, 1_200), (900, 7_000), (5_000, 40_000), 1_000, 500, 6_000)
    maybe(0.3, "dividend_income", (1, 700), (500, 15_000), (10_000, 90_000), 500)
    maybe(0.22, "property_income", (100, 9_000), (5_000, 40_000), 12_000)
    if "property_income" in a:
        maybe(0.6, "property_finance_costs", (50, 4_000), (2_000, 15_000))
    maybe(0.14, "self_employment_income", (1_001, 9_000), (9_000, 40_000), (-9_000, -100), (-30_000, -5_000))
    maybe(0.18, "gift_aid", (5, 400), (100, 5_000), 80)
    maybe(0.05, "blind_persons_allowance", 3_130)
    if g.random() < 0.12:
        k = g.integers(0, 3)
        x = r(g, 20, 600) if g.random() < 0.6 else r(g, 300, 8_000)
        a["other_tax_credits"] = x
        if k:
            a["community_investment_tax_relief"] = x if k == 1 else float(np.round(x * g.uniform(0.2, 0.9), 2))
    maybe(0.12, "unused_pension_annual_allowance", 20_000, 60_000, 140_000)
    if age >= 66:
        a["state_pension"] = r(g, 0, 12_500)
        maybe(0.5, "private_pension_income", (100, 9_000), (5_000, 40_000))
    return a


def home(g, tight):
    age = int(g.choice([25, 38, 47, 58, 68, 72, 77], p=[0.2, 0.25, 0.2, 0.2, 0.07, 0.06, 0.02]))
    first = adult(g, True, age)
    fam = [first]
    if g.random() < 0.67 or tight:
        b = adult(g, g.random() < 0.4, int(g.choice([24, 36, 50, 67])))
        if g.random() < 0.35:
            b = {"age": 40, "employment_income": r(g, 0, 12_570)}
        elif g.random() < 0.4:
            b = {"age": 40, "employment_income": r(g, 12_000, 48_000)}
        fam.append(b)
        if age in (68, 72) and g.random() < 0.3:
            b["age"] = 95
            first["married_couples_allowance"] = float(g.choice([4_360, 7_000, 11_270]))
    if tight:  # around the election and the higher rate limit
        w = r(g, 44_000, 64_000)
        first.update(employment_income=w, employee_pension_contributions=float(np.round(w - r(g, 3_000, 20_000), 2)))
        for name, q, top in (("personal_pension_contributions", 0.6, 14_000), ("savings_interest_income", 0.5, 6_000), ("dividend_income", 0.4, 9_000)):
            first.pop(name, None)
            if g.random() < q:
                first[name] = r(g, 1, top)
    elif g.random() < 0.35:
        fam += [{"age": int(g.integers(0, 16))} for _ in range(g.integers(1, 4))]
    fams = [fam]
    if g.random() < 0.12:
        fams.append([adult(g, True, 23)])
    return "ENWS"[g.integers(0, 4)], fams


def draw(year, homes, seed):
    g = np.random.default_rng([seed, year, 99_173])
    return [home(g, g.random() < 0.3) for _ in range(homes)]


def build(year, homes, **options):
    people, units, places = {}, {}, {}
    for h, (nation, fams) in enumerate(homes):
        members = []
        for k, fam in enumerate(fams):
            names = [f"p{h}_{k}_{i}" for i in range(len(fam))]
            for n, one in zip(names, fam):
                people[n] = one
            units[f"b{h}_{k}"] = {"members": names}
            if len(fam) > 1 and fam[1]["age"] >= 18:
                units[f"b{h}_{k}"]["is_married"] = {year: True}
            members += names
        places[f"h{h}"] = {"members": members, "region": {year: REGIONS[nation]}}
    used = sorted({k for p in people.values() for k in p})
    situation = {
        "people": {n: {k: {year: p.get(k, 0)} for k in used} for n, p in people.items()},
        "benunits": units,
        "households": places,
    }
    return Simulation(situation=situation, **options), [n for n, fs in homes for _ in range(sum(len(x) for x in fs))]


def gather(sim, year, nations):
    c = lambda n: np.asarray(sim.calculate(n, year), dtype=float)
    unit = np.asarray(sim.populations["benunit"].members_entity_id)
    n = len(unit)
    f = {k: np.zeros(n) for k in KEYS}
    wages, trade = c("taxable_employment_income"), c("taxable_self_employment_income")
    other = c("net_income_before_trade_loss_relief") - c("taxable_property_income") - c("taxable_savings_interest_income") - c("taxable_dividend_income")
    f["O"], f["P"], f["V"], f["D"] = other, c("taxable_property_income"), c("taxable_savings_interest_income"), c("taxable_dividend_income")
    f["loss"] = c("trade_loss_relief_against_general_income")
    f["fin"] = c("property_finance_costs_relievable") * ~sim.calculate("uses_property_allowance", year).astype(bool)
    young = c("age") < 75
    earned = np.maximum(0, wages + trade)
    f["C"] = np.minimum(c("employee_pension_contributions"), earned) * young
    # s. 190: relief at source up to the greater of earnings and £3,600
    f["R"] = np.minimum(c("personal_pension_contributions"), np.maximum(0, np.maximum(earned, 3_600) - f["C"])) * young
    f["gift"] = c("gift_aid") * 1.25
    f["other"] = c("other_tax_credits")
    f["citr"] = np.minimum(c("community_investment_tax_relief"), f["other"])
    f["other"] = f["other"] - f["citr"]
    f["mca"] = c("married_couples_allowance_deduction")
    f["blind"] = c("blind_persons_allowance")
    f["excess"] = c("pension_annual_allowance_chargeable_amount")
    f["gives"] = c("marriage_allowance_relinquished")
    pair = c("is_claimant_or_partner") > 0
    total = np.bincount(unit, f["gives"] * pair)[unit]
    f["ma"] = 0.2 * (total - f["gives"]) * pair
    ani = np.where(pair, c("adjusted_net_income"), -1e9)
    order = np.lexsort((np.arange(n), -ani, unit))
    f["partner_ani"] = np.full(n, -1e9)
    for i, j in zip(order[:-1], order[1:]):
        if unit[i] == unit[j] and pair[i] and pair[j]:
            f["partner_ani"][i], f["partner_ani"][j] = ani[j], ani[i]
    f["cb"] = c("child_benefit")[0] * 0 + np.asarray(sim.calculate("child_benefit", year), dtype=float)[unit] * pair
    exempt = np.zeros(n)
    for b in sim.tax_benefit_system.parameters(f"{year}-06-01").gov.hmrc.income_tax.charges.winter_fuel_payment.relevant_benefits:
        v = np.asarray(sim.calculate(b, year), dtype=float)
        exempt += v[unit] if len(v) != n else v
    f["wf"] = (c("winter_fuel_payment") + c("pension_age_winter_heating_payment")) * (exempt == 0)
    f["nation"] = np.array(nations)
    m = sim.tax_benefit_system.parameters(f"{year}-06-01")
    a = m.gov.hmrc.income_tax.reliefs.pension_tax_allowance
    if a.in_effect:
        top = 52 * float(m.gov.dwp.state_pension.new_state_pension.amount)
        full = np.ceil(round(0.2 * (top - 12_570), 6))
        f["pta"] = full * (c("months_since_state_pension_age") > -6)
    return f


def from_model(sim, year):
    m = sim.tax_benefit_system.parameters(f"{year}-06-01")
    t = m.gov.hmrc.income_tax
    s = t.rates.scotland.rates
    v = t.rates.savings
    q = t.rates.property
    return dict(
        pa=float(t.allowances.personal_allowance.amount), L1=float(t.rates.uk.thresholds[1]), L2=float(t.rates.uk.thresholds[2]),
        sav=[float(v.basic), float(v.higher), float(v.additional)], prop=[float(q.basic), float(q.higher), float(q.additional)],
        div=[float(x) for x in t.rates.dividends.rates[:3]], sl=[float(x) for x in s.thresholds[1:]], sr=[float(x) for x in s.rates], sprop=[float(x) for x in s.rates],
        pt0=52 * float(m.gov.dwp.state_pension.new_state_pension.amount), fin=float(q.basic), da=float(t.allowances.dividend_allowance),
    )


def study(year, homes_n, seed, **options):
    homes = draw(year, homes_n, seed)
    sim, nations = build(year, homes, **options)
    got = np.asarray(sim.calculate(PAY, year), dtype=float)
    f = gather(sim, year, nations)
    p = params(year, from_model(sim, year))
    return homes, sim, f, p, got
