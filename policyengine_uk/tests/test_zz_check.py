import math
import random
import numpy as np
import pytest
from policyengine_uk import Simulation

AM = {2015: (2290, 8355, 3220, 27700, 10600, 31785, 1060), 2018: (2390, 8695, 3360, 28900, 11850, 34500, 1190), 2024: (3070, 11080, 4280, 37000, 12570, 37700, 1260), 2026: (3250, 11700, 4530, 39200, 12570, 37700, 1260)}


def bill(inc, gift, bpa, mca, red, year, cut=0, ma=0):
    B, MX, MN, L, PA, BL, _ = AM[year]
    ani = inc - gift * 1.25
    pa = max(0, math.ceil(PA - max(0, ani - 100000) / 2)) - cut
    T = max(0, inc - pa - bpa)
    lim = BL + gift * 1.25
    t = 0.2 * min(T, lim) + 0.4 * max(0, min(T, 150000 - 12570 * 0 + gift * 1.25) - lim)
    return max(0, t - red - mca * 0.1 - ma), T <= lim, t


def law(c, year):
    B, MX, MN, L, PA, BL, TR = AM[year]
    inc, gift, sex, blind, cb, eb, em, claim, old, red = (c[k] for k in ("inc", "gift", "sex", "blind", "cb", "eb", "em", "claim", "old", "red"))
    bpa = [eb[i] if eb[i] else (B if blind[i] and cb[i] else 0) for i in (0, 1)]
    mca = list(em)
    if claim and not any(em):
        men = [i for i in (0, 1) if sex[i] == "MALE"]
        who = men[0] if old and len(men) == 1 else (None if inc[0] == inc[1] else int(inc[1] > inc[0]))
        if who is not None:
            mca[who] = max(MN, MX - 0.5 * max(0, inc[who] - gift[who] * 1.25 - L))
    none = [bill(inc[i], gift[i], bpa[i], mca[i], red[i], year)[0] for i in (0, 1)]
    if claim or any(em):
        return none, True
    best = sum(none)
    for e in (0, 1):
        o = 1 - e
        a = bill(inc[e], gift[e], bpa[e], 0, red[e], year, cut=TR); b = bill(inc[o], gift[o], bpa[o], 0, red[o], year, ma=TR * 0.2)
        if a[1] and b[1] and b[0] < none[o] - 1e-9:
            best = min(best, a[0] + b[0])
    return best, False


@pytest.mark.parametrize("year", list(AM))
@pytest.mark.parametrize("region", ["LONDON", "WALES"])
def test_law(year, region):
    q = random.Random(year + len(region)); C = []
    P, H, BU = {}, {}, {}
    for i in range(160):
        a = q.choice([0, 9000, 12570, 14000, 30000, 30000.01, 33333.33, 39200, 44200.5, 60000, 71234.56, 99999.99, 104000, 120000, q.randrange(0, 9000000) / 100])
        b = q.choice([a, a, a + 0.01, max(0, round(a - 0.01, 2)), q.randrange(0, 9000000) / 100])
        c = dict(inc=[a, round(b, 2)], gift=[q.choice([0, 0, 800]), 0], sex=q.choice([["MALE", "FEMALE"], ["FEMALE", "MALE"], ["MALE", "MALE"], ["FEMALE", "FEMALE"]]),
                 blind=[q.random() < .5, q.random() < .5], cb=[q.random() < .6, q.random() < .6], eb=[q.choice([0, 0, 0, 2000]), q.choice([0, 0, 0, 1000])],
                 em=q.choice([[0, 0], [0, 0], [0, 0], [4360, 0], [0, 1000], [2000, 2000]]), claim=q.random() < .6, old=q.random() < .6, red=[q.choice([0, 0, 500]), 0])
        C.append(c)
        m = [f"a{i}", f"b{i}"]
        for j, n in enumerate(m):
            P[n] = {"age": {year: 100 if j == 0 else 97}, "gender": {year: c["sex"][j]}, "private_pension_income": {year: c["inc"][j]}, "gift_aid": {year: c["gift"][j]},
                    "is_blind": {year: c["blind"][j]}, "claims_blind_persons_allowance": {year: c["cb"][j]}, "other_tax_credits": {year: c["red"][j]}, "state_pension": {year: 0}}
            if c["eb"][j]:
                P[n]["blind_persons_allowance"] = {year: c["eb"][j]}
            if c["em"][j]:
                P[n]["married_couples_allowance"] = {year: c["em"][j]}
        if i % 4 == 0:
            P[f"k{i}"] = {"age": {year: 30}, "employment_income": {year: 25000}}
        BU[f"u{i}"] = {"members": m, "is_married": {year: True}, "claims_married_couples_allowance": {year: c["claim"]}, "married_couples_allowance_goes_to_husband": {year: c["old"]}}
        if i % 4 == 0:
            BU[f"v{i}"] = {"members": [f"k{i}"]}; m = m + [f"k{i}"]
        H[f"h{i}"] = {"members": m, "region": {year: region}}
    sim = Simulation(situation=dict(people=P, benunits=BU, households=H))
    tax = sim.calculate("income_tax_before_winter_fuel_payment_charge", year).astype(float)
    pos = {p: j for j, p in enumerate(sim.populations["person"].ids)}
    out = []; n = 0
    for i, c in enumerate(C):
        got = [tax[pos[f"a{i}"]], tax[pos[f"b{i}"]]]
        e, each = law(c, year)
        d = max(abs(g - x) for g, x in zip(got, e)) if each else abs(sum(got) - e)
        if d > 0.02:
            n += 1; out.append(f"{c}: model {got} law {e}")
    raise AssertionError(f"SUMMARY {year} {region}: {n} of {len(C)} differ | " + " | ".join(out[:6]))


def test_landlord_and_reform():
    y = 2026
    def sim(reform=None, claim=True, **extra):
        P = {"h": {"age": {y: 92}, "gender": {y: "MALE"}, "private_pension_income": {y: 41000}, "property_rental_income": {y: 3000}, "property_income": {y: 2500}, "property_finance_costs": {y: 900}, **{k: {y: v} for k, v in extra.items()}},
             "w": {"age": {y: 88}, "gender": {y: "FEMALE"}, "private_pension_income": {y: 15000}}}
        return Simulation(situation=dict(people=P, benunits={"b": {"members": ["h", "w"], "is_married": {y: True}, "claims_married_couples_allowance": {y: claim}}}, households={"x": {"members": ["h", "w"], "region": {y: "LONDON"}}}), reform=reform)
    out = []
    for name, s in dict(base=sim(), no=sim(claim=False), double=sim({"gov.hmrc.income_tax.allowances.married_couples_allowance.maximum": {"2026-01-01.2030-12-31": 20000}}), blind=sim(is_blind=True, claims_blind_persons_allowance=True), zero=sim(married_couples_allowance=0)).items():
        out.append((name, *[s.calculate(v, y).tolist() for v in ("income_tax", "married_couples_allowance_from_claim", "uses_property_allowance", "adjusted_net_income")]))
        out.append([s.calculate("blind_persons_allowance_from_claim", z).tolist() for z in (2027, 2028, 2030)])
    raise AssertionError(f"SUMMARY landlord {out}")
