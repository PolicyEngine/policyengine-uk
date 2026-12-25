"""Throwaway reader's test: prints a table and fails on purpose. Not for merging."""

import math
from fractions import Fraction as F

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.tests.test_zz_reader_t1 import OUT, draw, sim

SYS = CountryTaxBenefitSystem()
V = "housing_costs_minimum_guarantee_addition"
COST = "pension_credit_eligible_housing_costs"


def scale(year):
    p = SYS.parameters(f"{year}-04-30").gov.dwp.pension_credit.guarantee_credit.non_dependant_deduction
    return [round(float(t), 2) for t in p.thresholds], [round(float(a), 4) for a in p.amounts]


def homes(year, n, seed):
    r = np.random.default_rng(seed * 1000 + year)
    pick = lambda *a: a[int(r.integers(0, len(a)))]
    t, _ = scale(year)
    edges = [0] + [x * 52 for x in t[1:]] + [x * 52 - 1 for x in t[1:]] + [100 * 52, 700 * 52]
    ppl, bus, hhs = {}, {}, {}
    for h in range(n):
        names = []
        nf = 1 + int(r.choice([1, 1, 2, 3]))
        for f in range(nf):
            owner = f == 0 or r.random() < 0.15
            mem = []
            for a in range(1 + int(r.random() < 0.45)):
                k = f"h{h}f{f}a{a}"
                p = {"is_claimant_or_partner": True, "age": int(pick(68, 72, 85)) if owner else int(pick(17, 18, 19, 24, 25, 40, 58, 71, 88))}
                if a and not owner:
                    p["age"] = max(18, ppl[f"h{h}f{f}a0"]["age"] - int(pick(0, 3)))
                if owner:
                    p["state_pension"] = 52.0 * int(pick(100, 200, 240))
                    if f == 0 and r.random() < 0.08:
                        p["is_blind"] = True
                else:
                    p["employment_income"] = float(pick(*edges))
                    p["weekly_hours"] = float(pick(0, 15, 16, 35))
                    p["self_employment_income"] = float(pick(0, 0, 0, -3000, 5000))
                    p["savings_interest_income"] = float(pick(0, 0, 250))
                    if p["age"] > 66:
                        p["state_pension"] = 52.0 * int(pick(0, 120, 230))
                    elif r.random() < 0.12:
                        p["statutory_maternity_pay"] = 194.0 * 40
                    if p["age"] < 30 and r.random() < 0.2:
                        p["is_in_full_time_education"] = True
                    if (r.random() < 0.08) if a == 0 else "pays_rent_to_householder" in ppl[f"h{h}f{f}a0"]:
                        p["pays_rent_to_householder"] = True
                ppl[k] = p
                mem.append(k)
            for c in range(0 if owner else int(pick(0, 0, 1, 2))):
                k = f"h{h}f{f}c{c}"
                ppl[k] = {"age": int(r.integers(0, 15)), "is_claimant_or_partner": False}
                mem.append(k)
            bus[f"h{h}f{f}"] = {"members": mem, "claims_all_entitled_benefits": bool(owner or r.random() < 0.7), COST: float(pick(20, 60.01, 150, 200)) * 52 if owner else 0.0}
            names += mem
        hhs[f"h{h}"] = {"members": names, "region": str(pick("LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND")), "tenure_type": "OWNED_OUTRIGHT", "council_tax": 1500.0}
    return ppl, bus, hhs


FAM = ("universal_credit", "child_benefit", "child_tax_credit", "working_tax_credit", "income_support", "pension_credit", "universal_credit_pre_benefit_cap")
PER = ("uc_individual_earned_income", "employment_income", "statutory_maternity_pay", "state_pension", "savings_interest_income", "social_security_income", "is_on_pension_credit", "is_on_income_support", "is_on_income_based_jsa", "is_on_income_related_esa", "weekly_hours", "jsa_income", "esa_income")


@pytest.mark.parametrize("part", [0, 1, 2])
def test_law(part):
    rows = []
    for year in (2015, 2017, 2019, 2021, 2023, 2024, 2025, 2026, 2027, 2030)[part::3]:
        d = homes(year, 110, 4)
        zero = sim(d, year, {b: {COST: 0.0} for b in d[1]})
        s = sim(d, year)
        got = dict(zip(d[1], s.calculate(V, year)))
        fam = {v: dict(zip(d[1], np.asarray(zero.calculate(v, year), float))) for v in FAM if v in SYS.variables}
        per = {v: dict(zip(d[0], np.asarray(zero.calculate(v, year), float))) for v in PER if v in SYS.variables}
        unread = [v for v in FAM + PER if v not in SYS.variables]
        t, amt = scale(year)
        n, bad = 0, {}
        for h in d[2]:
            fams = [b for b in d[1] if b.split("f")[0] == h]
            costs = {b: F(str(round(d[1][b][COST] * 100))) for b in fams if d[1][b][COST] > 0}
            each = []
            note = set()
            for b in fams:
                if b in costs:
                    continue
                ad = [m for m in d[1][b]["members"] if "a" in m[2:]]
                g = 0
                for m in ad:
                    p = d[0][m]
                    g += p["employment_income"] + max(p["self_employment_income"], 0) + p["savings_interest_income"] + per["statutory_maternity_pay"][m] + per["state_pension"][m] + per.get("jsa_income", {}).get(m, 0) + per.get("esa_income", {}).get(m, 0)
                for v in FAM[:6]:
                    g += fam[v][b]
                if fam["child_tax_credit"][b] + fam["working_tax_credit"][b] > 0:
                    note.add("tax credits")
                if fam["income_support"][b] + sum(per.get(q, {}).get(m, 0) for q in ("jsa_income", "esa_income") for m in ad) > 0:
                    note.add("IS/JSA/ESA")
                if fam["pension_credit"][b] > 0:
                    note.add("PC partner")
                lodge = any(d[0][m].get("pays_rent_to_householder") for m in ad)
                best = 0
                for m in ad:
                    p = d[0][m]
                    if p["age"] < 18 or p.get("pays_rent_to_householder"):
                        continue
                    if p.get("is_in_full_time_education") or per["is_on_pension_credit"][m]:
                        continue
                    if p["age"] < 25 and (per["is_on_income_support"][m] or per["is_on_income_based_jsa"][m] or per["is_on_income_related_esa"][m] or (fam["universal_credit_pre_benefit_cap"][b] > 0 and per["uc_individual_earned_income"][m] <= 0)):
                        continue
                    work = p["weekly_hours"] >= 16 and not per["is_on_income_support"][m] and not per["is_on_income_based_jsa"][m]
                    i = max(k for k, x in enumerate(t) if g / 52 >= x - 1e-6) if work else 0
                    best = max(best, amt[i])
                each.append((best, lodge))
            for b in costs:
                wk = F(math.ceil(costs[b] / 52))
                ex = any(d[0][m].get("is_blind") for m in d[1][b]["members"])
                tot = F(0)
                for best, lodge in each:
                    q = F(str(best)) * 100 * costs[b] / sum(costs.values())
                    tot += q if len(costs) == 1 else (q + F(1, 2)) // 1
                want = float(wk if ex else max(0, wk - tot)) / 100
                n += 1
                if abs(want - got[b] / 52) > 0.006:
                    key = "+".join(sorted(note)) or "other"
                    bad.setdefault(key, []).append((round(got[b] / 52 - want, 2), b, round(want, 2), round(got[b] / 52, 2)))
        # Other families' own results must not move.
        idle = [i for i, b in enumerate(d[1]) if d[1][b][COST] == 0]
        still = all(np.allclose(np.asarray(s.calculate(v, year), float)[idle], np.asarray(zero.calculate(v, year), float)[idle], atol=0.01) for v in ("universal_credit", "pension_credit", "housing_benefit", "child_benefit"))
        dn = s.calculate("household_net_income", year) - zero.calculate("household_net_income", year)
        dpc = s.calculate("pension_credit", year, map_to="household") - zero.calculate("pension_credit", year, map_to="household")
        rows.append(f"LAW {year} families {n} off { {k: len(v) for k, v in bad.items()} } others unmoved {still}; net up {int((dn > .01).sum())} down {int((dn < -.01).sum())} min {dn.min():.2f}; PC down {int((dpc < -.01).sum())}; not variables {unread}")
        for k, v in bad.items():
            v.sort(key=lambda z: -abs(z[0]))
            rows.append(f"   {k}: got-want, family, want, got {v[:4]}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def home(year, adult, others=None, same_unit=False, owner=None, fam=None, house=None, cost=150, claim=False):
    ppl = {"owner": {"age": 70, "state_pension": 200 * 52, "is_household_head": True, **(owner or {})}, "adult": {"is_household_head": False, **adult}, **(others or {})}
    rest = list(ppl)[1:]
    bus = {"o": {"members": ["owner"] + (rest if same_unit else []), "claims_all_entitled_benefits": True, COST: cost * 52.0}}
    if not same_unit:
        bus["x"] = {"members": rest, "claims_all_entitled_benefits": claim, **(fam or {})}
    return sim((ppl, bus, {"h": {"members": list(ppl), "region": "NORTH_EAST", "tenure_type": "OWNED_OUTRIGHT", "council_tax": 1500.0, **(house or {})}}), year)


def line(name, s, year, cost=150):
    a = s.calculate(V, year)[0] / 52
    hb = s.calculate("household_benefits_individual_non_dep_deduction", year) / 52
    return f"HOME {name}: addition {a:.2f} deduction {cost - a:.2f}; Housing Benefit rule {np.round(hb, 2).tolist()}; PC {s.calculate('pension_credit', year)[0] / 52:.2f}"


def test_homes():
    w7 = {"age": 45, "weekly_hours": 35, "employment_income": 700 * 52}
    rows = [
        line("son 700, pays nothing", home(2026, w7), 2026),
        line("son 700 pays 80 rent, unknown", home(2026, {**w7, "rent_paid_as_lodger": 4160}), 2026),
        line("son 700 pays 80 rent, CLOSE_RELATIVE", home(2026, {**w7, "rent_paid_as_lodger": 4160, "householder_relationship": "CLOSE_RELATIVE"}), 2026),
        line("son 700 pays 80 rent, PARENT commercial", home(2026, {**w7, "rent_paid_as_lodger": 4160, "householder_relationship": "PARENT", "householder_rent_agreement_type": "COMMERCIAL"}), 2026),
        line("friend 700 pays 80 rent, NON_COMMERCIAL", home(2026, {**w7, "rent_paid_as_lodger": 4160, "householder_rent_agreement_type": "NON_COMMERCIAL"}), 2026),
        line("friend 700 pays 80 rent, NOT_CLOSE_RELATIVE", home(2026, {**w7, "rent_paid_as_lodger": 4160, "householder_relationship": "NOT_CLOSE_RELATIVE"}), 2026),
        line("son 45 on 700 in owner's own unit", home(2026, w7, same_unit=True), 2026),
        line("same, flags given", home(2026, {**w7, "is_claimant_or_partner": False}, same_unit=True, owner={"is_claimant_or_partner": True}), 2026),
        line("daughter 35h, SMP only 194", home(2026, {"age": 30, "weekly_hours": 35, "statutory_maternity_pay": 194 * 52}), 2026),
        line("student in_HE", home(2026, {"age": 21, "in_HE": True}), 2026),
        line("son away on operations", home(2026, {**w7, "is_away_on_armed_forces_operations": True}), 2026),
        line("ESA contributory 35h 250", home(2026, {"age": 40, "weekly_hours": 35, "employment_income": 250 * 52, "esa_contrib_reported": 90 * 52}), 2026),
        line("wages 191.99", home(2026, {"age": 40, "weekly_hours": 16, "employment_income": 191.99 * 52}), 2026),
        line("wages 604.99", home(2026, {"age": 40, "weekly_hours": 16, "employment_income": 604.99 * 52}), 2026),
        line("wages 605", home(2026, {"age": 40, "weekly_hours": 16, "employment_income": 605 * 52}), 2026),
    ]
    for year in (2016, 2019, 2022, 2024):
        kids = {"k1": {"age": 6}, "k2": {"age": 4}}
        s = home(year, {"age": 38, "weekly_hours": 35, "employment_income": 200 * 52}, kids, claim=True, fam={"would_claim_uc": False})
        rows.append(line(f"{year} son 200 two children tax credits CTC {s.calculate('child_tax_credit', year)[1] / 52:.2f} WTC {s.calculate('working_tax_credit', year)[1] / 52:.2f} CB {s.calculate('child_benefit', year)[1] / 52:.2f} UC {s.calculate('universal_credit', year)[1] / 52:.2f}", s, year))
    # Shared owner: rent met by Housing Benefit and a service charge in Pension Credit.
    for rep in (0, 1):
        o = {"housing_benefit_reported": 100.0} if rep else {}
        s = home(2026, w7, owner=o, house={"rent": 200 * 52.0, "tenure_type": "RENT_FROM_HA"})
        rows.append(line(f"shared owner rent 200, HB {s.calculate('housing_benefit', 2026)[0] / 52:.2f} HB deduction {s.calculate('housing_benefit_non_dep_deductions', 2026)[0] / 52:.2f} reported {rep}", s, 2026))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def test_pennies():
    N = 20000
    s = Simulation(situation={"people": {"p": {"age": {2026: 70}, "state_pension": {2026: 5200}}}, "benunits": {"b": {"members": ["p"], COST: {2026: 0}}}, "households": {"h": {"members": ["p"]}}, "axes": [[{"name": COST, "count": N, "min": 0.52, "max": 0.52 * N, "period": 2026}]]})
    c = np.round(np.asarray(s.calculate(COST, 2026), float), 2)
    got = np.round(np.asarray(s.calculate(V, 2026), float) / 52 * 100, 3)
    want = np.array([math.ceil(F(str(x)) * 100 / 52) for x in c])
    off = np.abs(got - want) > 0.05
    rows = [f"PENNY whole pence a week {N}: {int(off.sum())} off {list(zip(c[off][:4], got[off][:4], want[off][:4]))}"]
    r = np.random.default_rng(1)
    amounts = np.round(r.uniform(1, 9000, 400), 2)
    bad = []
    for x in amounts[:60]:
        g = home(2026, {"age": 40, "pays_rent_to_householder": True}, cost=float(x) / 52).calculate(V, 2026)[0] / 52 * 100
        if abs(g - math.ceil(F(str(x)) * 100 / 52)) > 0.05:
            bad.append((float(x), float(g)))
    rows.append(f"PENNY any year amount 60: {len(bad)} off {bad[:4]}")
    # Order of calculation.
    d = homes(2026, 40, 8)
    a, b = sim(d, 2026), sim(d, 2026)
    x1 = a.calculate(V, 2026); a.calculate("household_net_income", 2026)
    b.calculate("household_net_income", 2026); x2 = b.calculate(V, 2026)
    rows.append(f"ORDER same {np.array_equal(x1, x2)} net same {np.array_equal(a.calculate('household_net_income', 2026), b.calculate('household_net_income', 2026))}")
    for y in (2015, 2018, 2021, 2026, 2028, 2031):
        t, m = scale(y)
        q = SYS.parameters(f"{y}-04-30").gov.dwp.housing_benefit.non_dep_deduction.amount
        rows.append(f"SCALE {y} {t} {m} equals Housing Benefit {np.allclose(t, q.thresholds, atol=.005) and np.allclose(m, q.amounts, atol=.005)}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
