"""Throwaway reader's test: prints a table and fails on purpose. Not for merging."""

import zlib
from collections import defaultdict

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.variables.gov.dwp import _legacy_award_payee as P

REGIONS = ["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
NEW = hasattr(P, "eligible_payees")
HH = ["household_net_income", "hbai_household_net_income", "gov_spending"]
BU = ["esa_income", "jsa_income", "income_support", "housing_benefit", "council_tax_benefit", "universal_credit", "pension_credit", "uc_LCWRA_element", "winter_heating_payment", "extended_childcare_entitlement"]
PP = ["is_on_income_related_esa", "is_on_income_based_jsa", "has_own_esa_award", "esa_includes_support_component", "bursary_fund_16_to_19", "maintenance_loan"]


def draw(year, n, seed, sc):
    r = np.random.default_rng(seed * 100 + year)
    pick = lambda *a: a[int(r.integers(0, len(a)))]
    ppl, bus, hhs = {}, {}, {}
    for h in range(n):
        names = []
        for f in range(1 + int(r.random() < 0.3)):
            mem = []
            couple = r.random() < 0.85
            ages = [int(pick(19, 24, 25, 35, 45, 55, 62, 65, 66, 68)) + 0 for _ in range(1 + couple)]
            if couple and ages[0] == ages[1]:
                ages[1] -= 1
            for a, age in enumerate(ages):
                k = f"h{h}f{f}a{a}"
                hrs = float(pick(0, 0, 0, 10, 15.9, 16, 20, 23.9, 24, 35))
                p = {"age": age, "is_claimant_or_partner": True, "weekly_hours": hrs}
                p["employment_income"] = 0.0 if not hrs else float(pick(20 * 52, 100 * 52, 200 * 52, 400 * 52))
                p["self_employment_income"] = float(pick(0, 0, 0, 0, -3000, 2000))
                x, y = float(pick(0, 1200, 4000)), float(pick(0, 1200, 4000))
                if sc == "ESArep":
                    p["esa_income_reported"] = x
                if sc == "JSArep":
                    p["jsa_income_reported"] = x
                z = pick(None, True, False)
                if sc in ("ESArep", "ESAent") and z is not None:
                    p["esa_includes_support_component"] = z
                if r.random() < 0.2:
                    p["esa_contrib"] = 2600.0
                if r.random() < 0.15:
                    p["care_hours"] = 40.0
                    p["would_claim_carers_allowance"] = True
                if age < 25 and r.random() < 0.3:
                    p["current_education"] = "TERTIARY"
                ppl[k] = p
                mem.append(k)
            for c in range(int(pick(0, 0, 1, 3))):
                k = f"h{h}f{f}c{c}"
                ppl[k] = {"age": int(r.integers(0, 16)), "is_claimant_or_partner": False}
                mem.append(k)
            b = {"members": mem, "would_claim_uc": False, "would_claim_housing_benefit": True, "claims_all_entitled_benefits": True}
            amt = float(pick(1000, 5200, 9000))
            if sc in ("ESAent", "ESAinf"):
                b["esa_income"] = amt
            if sc == "JSAent":
                b["jsa_income"] = amt
            if r.random() < 0.6:
                b["housing_benefit_pre_benefit_cap"] = float(pick(8000, 14000, 20000, 28000))
            bus[f"h{h}f{f}"] = b
            names += mem
        hhs[f"h{h}"] = {"members": names, "region": str(pick(*REGIONS)), "tenure_type": "RENT_PRIVATELY", "rent": float(pick(5000, 9000, 15000)), "council_tax": 1500.0, "savings": float(pick(0, 0, 5000, 10_000))}
    return ppl, bus, hhs


def sim(d, year, reform=None, flip=False):
    def w(g):
        return {k: {a: ((b[::-1] if flip else b) if a == "members" else {year: b}) for a, b in v.items()} for k, v in g.items()}

    ppl, bus, hhs = map(w, d)
    if flip:
        ppl = dict(reversed(ppl.items()))
    return Simulation(situation={"people": ppl, "benunits": bus, "households": hhs}, **({"reform": reform} if reform else {}))


def values(s, year):
    have = s.tax_benefit_system.variables
    out = {}
    for n in HH + BU + PP:
        if n in have:
            out[n] = (have[n].entity.key, np.asarray(s.calculate(n, year), dtype=float), list(s.populations[have[n].entity.key].ids))
    return out


def as_main(monkeypatch, s):
    """Give the branch's simulation main's rule."""
    monkeypatch.setattr(P, "eligible_payees", lambda person, *a: np.zeros(person.count, bool))
    g = s.tax_benefit_system.variables["has_own_esa_award"].formulas.peekitem(0)[1].__globals__

    def old(person, period, reported, can_claim=None):
        claimant = person("is_claimant_or_partner", period)
        head_first = person("is_benunit_head", period) * 1_000 + person("age", period)
        return claimant & (person.get_rank(person.benunit, -head_first, condition=claimant) == 0)

    monkeypatch.setitem(g, "is_payee_of_couple_award", old)


def law(d, year, v, s, sc):
    """Payees who cannot claim while the other member can: my own reading."""
    ids = v["is_on_income_related_esa"][2]
    idx = {k: i for i, k in enumerate(ids)}
    esa = sc.startswith("ESA")
    on = v["is_on_income_related_esa" if esa else "is_on_income_based_jsa"][1] > 0
    sp = np.asarray(s.calculate("is_SP_age", year)) > 0
    rem = np.asarray(s.calculate("esa_income_claimant_remunerative_work", year)) > 0
    car = np.asarray(s.calculate("is_carer_for_benefits", year)) > 0
    bad = both = n = badage = 0
    ex = ""
    for b, u in d[1].items():
        c = [k for k in u["members"] if d[0][k].get("is_claimant_or_partner")]
        got = [k for k in c if on[idx[k]]]
        if not got:
            continue
        n += 1
        can = []
        for k in c:
            q = d[0][k]
            o = [j for j in c if j != k and d[0][j]["weekly_hours"] >= 24 and not (esa and car[idx[j]])]
            ok = not o and not ((sp[idx[k]] or rem[idx[k]]) if esa else q["weekly_hours"] >= 16)
            can += [k] if ok else []
        if can and not set(got) <= set(can):
            bad += 1
            ex = ex or f"{[(d[0][k], k in got) for k in c]}"
        if not esa:
            can2 = [k for k in can if not sp[idx[k]]]
            badage += bool(can2) and not set(got) <= set(can2)
        both += len(got) > 1
    return n, bad, both, badage, ex


REF = {"none": None, "h16": {"gov.dwp.ESA.income.remunerative_work.partner_hours": {"2015-01-01.2035-12-31": 16}, "gov.dwp.JSA.remunerative_work.claimant_hours": {"2015-01-01.2035-12-31": 24}}}
SC = ["ESArep", "ESAent", "ESAinf", "JSAent", "JSArep"]
YEARS = [2015, 2016, 2017, 2019, 2020, 2022, 2024, 2025, 2026, 2027, 2030]


@pytest.mark.parametrize("sc", SC)
def test_crc(sc):
    rows = []
    for year in YEARS:
        s = sim(draw(year, 40, 5, sc), year)
        v = values(s, year)
        c = " ".join(f"{zlib.crc32(np.round(x[1], 2).astype(np.float32).tobytes()):08x}" for x in v.values()); rows.append(f"{year} {zlib.crc32(c.encode()):08x}")
    pytest.fail("CRC "+sc+" "+" | ".join(rows), pytrace=False)


@pytest.mark.skipif(not NEW, reason="branch only")
@pytest.mark.parametrize("sc", SC)
def test_compare(sc, monkeypatch):
    rows, tot, ex, lawn, lawo = [], defaultdict(lambda: [0, 0, 0.0, 0.0, set()]), {}, np.zeros(4, int), np.zeros(4, int)
    flips = 0
    exl = ""
    crc = {}
    for rn, rf in REF.items():
        for year in YEARS if rn == "none" else [2019, 2025]:
            d = draw(year, 40, 5, sc)
            sn = sim(d, year, rf)
            n = values(sn, year)
            if rn == "none":
                a, b = law(d, year, n, sn, sc)[:4], law(d, year, n, sn, sc)[4]
                lawn += np.array(a)
                exl = exl or b
                fl = values(sim(d, year, rf, flip=True), year)
                for k in ("housing_benefit", "household_net_income"):
                    m = dict(zip(fl[k][2], fl[k][1]))
                    flips += sum(abs(m[i] - x) > 0.02 for i, x in zip(n[k][2], n[k][1]))
            with monkeypatch.context() as mp:
                so = sim(d, year, rf)
                as_main(mp, so)
                o = values(so, year)
                if rn == "none":
                    lawo += np.array(law(d, year, o, so, sc)[:4])
                    crc[year] = " ".join(f"{zlib.crc32(np.round(x[1], 2).astype(np.float32).tobytes()):08x}" for x in o.values())
            for k, (ent, x, ids) in n.items():
                df = x - o[k][1]
                for i in np.flatnonzero(np.abs(df) > 0.005):
                    t = tot[rn, k]
                    t[0 if df[i] > 0 else 1] += 1
                    t[2], t[3] = max(t[2], df[i]), min(t[3], df[i])
                    t[4].add(year)
                    key = (k, df[i] > 0)
                    if k in ("housing_benefit", "council_tax_benefit", "universal_credit", "winter_heating_payment", "extended_childcare_entitlement", "uc_LCWRA_element", "maintenance_loan") and key not in ex:
                        h = ids[i].split("f")[0] if ent != "household" else ids[i]
                        ex[key] = f"EX {sc} {rn} {year} {k} {o[k][1][i]:.0f}->{x[i]:.0f} {ids[i]} {d[2][h]['region']} " + str([(q, {a: b for a, b in d[0][q].items() if b and a != 'is_claimant_or_partner'}) for q in d[2][h]["members"]])[:330]
    rows.append(f"LAW {sc} new n/bad/both/jsa-over-pension-age {lawn} old {lawo} flips {flips} {exl[:260]}")
    for (rn, k), t in tot.items():
        rows.append(f"MOVE {sc} {rn} {k} up {t[0]} down {t[1]} max {t[2]:.2f} min {t[3]:.2f} years {sorted(t[4])}")
    rows += ex.values()
    rows = ["E   " + x for x in rows]
    rows.append(f"E   OLD {sc} " + " | ".join(f"{y} {zlib.crc32(c.encode()):08x}" for y, c in crc.items()))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
