"""Checker's throwaway probe: hand-written tax rules against the model."""
import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

HB = "housing_benefit_applicable_income"
IS = "income_support_applicable_income"
SCOT = {
    2024: [(0, .19), (2_306, .20), (13_991, .21), (31_092, .42), (62_430, .45), (125_140, .48)],
}


def schedule(x, bands):
    tax = 0.0
    for i, (low, rate) in enumerate(bands):
        high = bands[i + 1][0] if i + 1 < len(bands) else np.inf
        tax += rate * max(0.0, min(x, high) - low)
    return tax


def tax_due(pay, other, letting, *, workplace, personal, gift, finance, blind, scottish, year, pa=12_570, brl=37_700, hr=125_140, rates=(.2, .4, .45)):
    """ITA 2007 ss. 10, 23, 35, 58; FA 2004 ss. 188-193; ITTOIA s. 274AA. Non-savings only."""
    total = pay + other + letting
    wp = min(workplace, pay)
    ras = min(personal, max(pay, 3_600) - wp)
    ani = total - wp - ras - gift
    allowance = max(0.0, pa - np.floor(max(0.0, ani - 100_000) / 2)) + blind
    ati = max(0.0, total - wp - allowance)
    taxable = ati
    if scottish:
        bands = SCOT[year]
        ext = [(l + (gift if l > 2_306 else 0), r) for l, r in bands]
        if ras and taxable > 13_991 + gift:
            ext = [(l + ras if l > 2_306 else l, r) for l, r in ext]
    else:
        up = gift + (ras if taxable > brl + gift else 0)
        ext = [(0, rates[0]), (brl + up, rates[1]), (hr + up, rates[2])]
    due = schedule(taxable, ext)
    return max(0.0, due - 0.2 * min(finance, letting, ati))


def run(people_by_home, year, areas, benunit=None, reform=None, child=False, council=None):
    people, benunits, households = {}, {}, {}
    for n, home in enumerate(people_by_home):
        names = [f"p{n}_{k}" for k in range(len(home))]
        for name, p in zip(names, home):
            people[name] = {k: {year: v} for k, v in p.items()}
        members = list(names)
        if child:
            people[f"c{n}"] = {"age": {year: 5}}
            members.append(f"c{n}")
        benunits[f"b{n}"] = {"members": members, "would_claim_uc": {year: False}, "would_claim_pc": {year: False}, "is_married": {year: False}, **{k: {year: v} for k, v in (benunit or {}).items()}}
        households[f"h{n}"] = {"members": members, "region": {year: areas[n % len(areas)]}, "tenure_type": {year: "RENT_FROM_COUNCIL"}, "rent": {year: 10_400}}
        if council:
            households[f"h{n}"]["local_authority"] = {year: council[n % len(council)]}
    s = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=s, scenario=reform) if reform else Simulation(situation=s)


def drawn(rng, n, trade=False):
    def some(ch, hi):
        return np.where(rng.random(n) < ch, np.round(rng.uniform(1, hi), 2), 0.0)
    scale = rng.choice([15_000, 50_000, 130_000], n)
    f = some(.4, 20_000)
    d = {
        "employment_income": np.round(rng.uniform(1, scale), 2),
        "private_pension_income": some(.8, scale),
        "miscellaneous_income": some(.3, 8_000),
        "sublet_income": some(.35, 25_000),
        "gift_aid": some(.3, 4_000),
        "personal_pension_contributions": some(.5, 25_000),
        "employee_pension_contributions": some(.3, 6_000),
        "blind_persons_allowance": some(.1, 3_000),
        "property_income": f,
        "property_finance_costs": some(.7, 25_000) * (f > 0),
        "dividend_income": some(.3, 10_000),
    }
    # Exact edges in a tenth of the draws.
    edge = rng.random(n) < .1
    d["employment_income"] = np.where(edge, rng.choice([12_570, 50_270, 100_000, 125_140], n), d["employment_income"])
    p = d["employment_income"]
    d["employment_income_tax_paid"] = np.round(np.where(rng.random(n) < .2, 0, rng.choice([.05, .2, .4, .6, 1.2], n) * p), 2)
    d["income_not_otherwise_charged"] = d["miscellaneous_income"]
    if trade:
        # A trade shares the £1,000 trading allowance: leave odd jobs out beside one.
        d["self_employment_income"] = some(.6, 60_000) * (d["miscellaneous_income"] == 0)
        d["property_income"] = d["property_finance_costs"] = np.zeros(n)
    return d


def homes_of(d, n, age=50):
    return [[{"age": age, "weekly_hours": 25, **{k: float(v[i]) for k, v in d.items()}}] for i in range(n)]


def other_tax(d, i, scottish, year, **law):
    g = lambda k: float(d[k][i])
    pay, pens = g("employment_income"), g("private_pension_income")
    misc = max(0.0, g("miscellaneous_income") - 1_000 * (year >= 2017))
    let = max(0.0, g("sublet_income") - 7_500)
    fin = max(0.0, g("property_finance_costs") - g("property_income"))
    # s. 783BD: the flat's profit of £1,000 or less uses the property allowance.
    kw = dict(workplace=g("employee_pension_contributions"), personal=g("personal_pension_contributions"), gift=g("gift_aid") / (1 - law.get("rates", (.2,))[0]), finance=fin, blind=g("blind_persons_allowance"), scottish=scottish, year=year, **law)
    both = tax_due(pay, pens + misc, let, **kw)
    alone = tax_due(pay, 0, 0, **kw)
    without = tax_due(0, pens + misc, let, **kw)
    highest = max(0.0, both - alone)
    r = g("employment_income_tax_paid")
    return min(highest, max(without, both - r)) if pens + misc + let > 0 else 0.0


@pytest.mark.parametrize("variable", [HB, IS])
def test_hand_rules_singles(variable):
    year, n = 2024, 2_400
    rng = np.random.default_rng(77)
    d = drawn(rng, n)
    areas = ["LONDON", "SCOTLAND", "WALES"]
    sim = run(homes_of(d, n), year, areas)
    got = np.asarray(sim.calculate(variable, year), float)
    ni = np.asarray(sim.calculate("ni_class_1_employee", year), float)
    bad = []
    for i in range(n):
        g = lambda k: float(d[k][i])
        # small flats have a property allowance choice of their own: skip those with interest
        if 0 < g("property_income") <= 2_500:
            continue
        pay = g("employment_income")
        half = (g("personal_pension_contributions") + g("employee_pension_contributions")) / 2
        taken = min(g("employment_income_tax_paid"), max(0, pay - ni[i] - half))
        net = max(0, pay - taken - ni[i] - half)
        ot = other_tax(d, i, areas[i % 3] == "SCOTLAND", year)
        inc = pay + g("private_pension_income") + g("miscellaneous_income") + max(0, g("sublet_income") - 1_040) - taken - ot - ni[i] - half - min(260, net)
        inc = max(0, inc)
        if abs(inc - got[i]) > .6:
            bad.append((i, areas[i % 3], round(got[i], 2), round(inc, 2), {k: float(v[i]) for k, v in d.items() if v[i]}))
    if bad:
        pytest.fail(f"{len(bad)} of {n}: " + " || ".join(map(str, bad[:8])), pytrace=False)


def test_hand_rules_under_a_reform():
    year, n = 2024, 900
    rng = np.random.default_rng(5)
    d = drawn(rng, n)
    reform = Scenario(parameter_changes={
        "gov.hmrc.income_tax.rates.uk[0].rate": {"2024-01-01.2030-12-31": .25},
        "gov.hmrc.income_tax.rates.uk[1].threshold": {"2024-01-01.2030-12-31": 30_000},
        "gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2024-01-01.2030-12-31": 10_000},
    })
    d["property_income"] = d["property_finance_costs"] = np.zeros(n)
    sim = run(homes_of(d, n), year, ["LONDON"], reform=reform)
    got = np.asarray(sim.calculate(HB, year), float)
    ni = np.asarray(sim.calculate("ni_class_1_employee", year), float)
    law = dict(pa=10_000, brl=30_000, rates=(.25, .4, .45))
    bad = []
    for i in range(n):
        g = lambda k: float(d[k][i])
        pay = g("employment_income")
        half = (g("personal_pension_contributions") + g("employee_pension_contributions")) / 2
        taken = min(g("employment_income_tax_paid"), max(0, pay - ni[i] - half))
        net = max(0, pay - taken - ni[i] - half)
        ot = other_tax(d, i, False, year, **law)
        inc = max(0, pay + g("private_pension_income") + g("miscellaneous_income") + max(0, g("sublet_income") - 1_040) - taken - ot - ni[i] - half - min(260, net))
        if abs(inc - got[i]) > .6:
            bad.append((i, round(got[i], 2), round(inc, 2), {k: float(v[i]) for k, v in d.items() if v[i]}))
    if bad:
        pytest.fail(f"{len(bad)} of {n}: " + " || ".join(map(str, bad[:8])), pytrace=False)


@pytest.mark.parametrize("year", [2025, 2026])
def test_hand_rules_in_the_four_councils(year):
    n = 1_600
    rng = np.random.default_rng(year + 9)
    d = drawn(rng, n, trade=True)
    councils = ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES", "WESTMINSTER"]
    sim = run(homes_of(d, n), year, ["LONDON"], council=councils)
    got = np.asarray(sim.calculate("council_tax_reduction_tax_deduction", year), float)
    ni = np.asarray(sim.calculate("ni_class_1_employee", year), float)
    bad = []
    for i in range(n):
        g = lambda k: float(d[k][i])
        pay, q = g("employment_income"), g("self_employment_income")
        blind = g("blind_persons_allowance") * (i % 4 != 3)
        # para 62: basic rate on the first 37,700, 40% above
        # s. 35: the allowance is withdrawn on all the income of the year.
        ani = pay + q + g("private_pension_income") + max(0, g("miscellaneous_income") - 1_000) + max(0, g("sublet_income") - 7_500) + g("dividend_income") - g("gift_aid") / .8
        ani -= min(g("personal_pension_contributions") + g("employee_pension_contributions"), max(pay + (q if q > 1_000 else 0), 3_600))
        t = max(0, q - max(0, 12_570 - max(0, ani - 100_000) / 2) - blind)
        notional = .2 * t + .06 * max(0, min(q, 50_270) - 12_570)
        wp, pp = g("employee_pension_contributions") / 2, g("personal_pension_contributions") / 2
        taken = min(g("employment_income_tax_paid"), max(0, pay - ni[i] - wp - max(0, pp - max(0, q - notional))))
        want = taken + other_tax(d, i, False, year) + ni[i] + notional
        if abs(want - got[i]) > .6:
            bad.append((i, councils[i % 4], round(got[i], 2), round(want, 2), {k: float(v[i]) for k, v in d.items() if v[i]}))
    if bad:
        pytest.fail(f"{len(bad)} of {n}: " + " || ".join(map(str, bad[:8])), pytrace=False)


def test_reviewers_payable_couple():
    out = []
    for claims in (False, True):
        for report in (0, None):
            worker = {"age": 55, "employment_income": 5_000, "savings_interest_income": 76_000}
            if report is not None:
                worker["employment_income_tax_paid"] = report
            sim = run([[worker, {"age": 55, "private_pension_income": 14_000, "savings_interest_income": 66_000}]], 2024, ["LONDON"], {"would_claim_child_benefit": claims, "housing_benefit_reported": 0} if False else {"would_claim_child_benefit": claims}, child=True)
            out.append((claims, report, float(sim.calculate(HB, 2024)[0]), float(sim.calculate("housing_benefit", 2024)[0]), [float(x) for x in sim.calculate("CB_HITC", 2024)]))
    a = {(c, r): inc for c, r, inc, _, _ in out}
    pytest.fail("FIGURES " + str(out), pytrace=False)


@pytest.mark.parametrize("swap", [False, True])
@pytest.mark.parametrize("scheme", ["hb", "is", "ctr"])
def test_charge_between_partners(scheme, swap):
    """With and without a Child Benefit claim: the difference is only the charge the couple's earnings add."""
    year = 2026 if scheme == "ctr" else 2024
    n = 900
    rng = np.random.default_rng(3)
    trade = scheme == "ctr"
    def person(rep):
        def some(ch, lo, hi):
            return float(np.round(rng.uniform(lo, hi), 0)) if rng.random() < ch else 0.0
        p = {"age": 55, "employment_income": some(.8, 1, 90_000), "private_pension_income": some(.7, 1, 90_000), "weekly_hours": 25, "dividend_income": some(.2, 1, 30_000)}
        if trade:
            p["self_employment_income"] = some(.4, 1, 60_000)
        if rep:
            p["employment_income"] = p["employment_income"] or 3_000.0
            p["employment_income_tax_paid"] = round(p["employment_income"] * float(rng.choice([0, .1, .3])), 2)
        return p
    homes = []
    for _ in range(n):
        a, b = person(True), person(False)
        homes.append([b, a] if swap else [a, b])
    var = {"hb": HB, "is": IS, "ctr": "council_tax_reduction_applicable_income"}[scheme]
    council = ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES", "WESTMINSTER"] if trade else None
    res, cb = {}, None
    for claims in (False, True):
        sim = run(homes, year, ["LONDON"], {"would_claim_child_benefit": claims}, child=True, council=council)
        res[claims] = np.asarray(sim.calculate(var, year), float)
        if claims:
            cb = np.asarray(sim.calculate("child_benefit", year), float)
            charge = np.asarray(sim.calculate("CB_HITC", year), float).reshape(n, 3)
    diff = res[False] - res[True]  # extra deduction with a claim
    bad = []
    moved = 0
    for i, home in enumerate(homes):
        me = 0 if swap else 1
        def pct(x):
            return min(100, max(0, np.floor((x - 60_000) / 200)))
        def inc(p, pay=True, prof=True):
            return p["private_pension_income"] + p["dividend_income"] + pay * p["employment_income"] + prof * (lambda q: q if q > 1_000 else 0)(p.get("self_employment_income", 0))
        def ch(pay, prof):
            x = [inc(p, pay, prof) for p in home]
            c = [0.0, 0.0]
            k = int(x[1] > x[0])
            c[k] = np.floor(pct(x[k]) / 100 * np.floor(cb[i]))
            return c
        full, none = ch(True, True), ch(False, False)
        added = full[me] - none[me]
        couple = sum(full) - sum(none)
        kept = max(0, min(added, couple))
        if trade:
            nowage = ch(False, True)
            on = nowage[me] - none[me]
            kept = kept - min(max(on, 0), kept)
        moved += added < 0 or none[me] > 0
        if abs(diff[i] - kept) > 3.5:
            bad.append((i, round(diff[i], 2), kept, full, none, list(charge[i]), home))
    if bad or moved <= 50:
        pytest.fail(f"moved {moved} bad {len(bad)} " + " || ".join(map(str, bad[:5])), pytrace=False)
