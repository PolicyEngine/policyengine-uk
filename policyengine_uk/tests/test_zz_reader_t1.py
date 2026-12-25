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
def test_flips(sc, monkeypatch):
    rows = []
    cnt = {"new": [0, 0, 0], "old": [0, 0, 0]}
    sh = {}
    for year in YEARS:
        d = draw(year, 40, 5, sc)
        for tag in ("new", "old"):
            with monkeypatch.context() as mp:
                res = []
                for flip in (False, True):
                    s = sim(d, year, None, flip)
                    if tag == "old":
                        as_main(mp, s)
                    m = {}
                    for v in ("household_net_income", "housing_benefit", "council_tax_benefit", "is_on_income_related_esa", "is_on_income_based_jsa", "esa_includes_support_component"):
                        e = s.tax_benefit_system.variables[v].entity.key
                        m[v] = dict(zip(s.populations[e].ids, np.asarray(s.calculate(v, year), float)))
                    if flip is False:
                        sh[year, tag] = m["household_net_income"], s
                    res.append(m)
                for v in m:
                    for i, x in res[0][v].items():
                        if abs(x - res[1][v][i]) > 0.02:
                            h = i.split("f")[0]
                            two = len({q.split("a")[0].split("c")[0] for q in d[2][h]["members"]}) > 1
                            cnt[tag][2 if v[:3] in ("is_", "esa") else int(two)] += 1
                            if not two and len(rows) < 2:
                                rows.append(f"E   FX {sc} {tag} {year} {v} {i} {x:.2f} {res[1][v][i]:.2f} " + str([(q, d[0][q]) for q in d[2][h]["members"]])[:260])
        n, o = sh[year, "new"], sh[year, "old"]
        if sc == "JSAent":
            for h, x in n[0].items():
                if abs(x - o[0][h]) > 0.02:
                    parts = []
                    for v in n[1].tax_benefit_system.variables.values():
                        if v.entity.key == "household" and v.value_type is float and len(parts) < 9:
                            pass
                    rows.append(f"E   NET {sc} {year} {h} {o[0][h]:.2f}->{x:.2f} {d[2][h]['region']} " + str([(q, {a: b for a, b in d[0][q].items() if b}) for q in d[2][h]["members"]])[:330])
    rows.append(f"E   FLIPS {sc} one-family/two-family/status {cnt}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


CH = {
    "eq both 45, comp on b": (dict(age=45), dict(age=45, esa_includes_support_component=True), dict(esa_income=3000.0)),
    "eq, a works 20h": (dict(age=45, weekly_hours=20.0, employment_income=10400.0), dict(age=45), dict(esa_income=5200.0)),
    "only worker reports": (dict(age=45, weekly_hours=20.0, employment_income=10400.0, esa_income_reported=5200.0), dict(age=42), {}),
    "only worker reports, award entered": (dict(age=45, weekly_hours=20.0, employment_income=10400.0, esa_income_reported=5200.0), dict(age=42), dict(esa_income=5200.0)),
    "partner works 30h": (dict(age=45), dict(age=42, weekly_hours=30.0, employment_income=9000.0), dict(esa_income=5200.0)),
    "partner carer 30h": (dict(age=45), dict(age=42, weekly_hours=30.0, employment_income=9000.0, care_hours=40.0, would_claim_carers_allowance=True), dict(esa_income=5200.0)),
    "68 and 55 jsa": (dict(age=68), dict(age=55), dict(jsa_income=5200.0)),
    "68 and 55 works 20 jsa": (dict(age=68), dict(age=55, weekly_hours=20.0, employment_income=9000.0), dict(jsa_income=5200.0)),
    "holder contrib younger, comp none": (dict(age=45), dict(age=42, esa_contrib=2600.0), dict(esa_income=5200.0)),
    "holder contrib works": (dict(age=45), dict(age=42, esa_contrib=2600.0, weekly_hours=20.0, employment_income=10400.0), dict(esa_income=5200.0)),
    "single works": (dict(age=45, weekly_hours=20.0, employment_income=10400.0), None, dict(esa_income=5200.0)),
}


def test_chosen(monkeypatch):
    rows = []
    for name, (a, b, u) in CH.items():
        for tag in ("old", "new"):
            with monkeypatch.context() as mp:
                line = []
                for flip in (False, True):
                    ppl = {k: {**v, "is_claimant_or_partner": True} for k, v in (("a", a), ("b", b)) if v}
                    d = (ppl, {"f": {"members": list(ppl), "would_claim_uc": False, "would_claim_housing_benefit": True, "housing_benefit_pre_benefit_cap": 20000.0, **u}}, {"h": {"members": list(ppl), "region": "NORTH_EAST"}})
                    s = sim(d, 2025, None, flip)
                    if tag == "old":
                        as_main(mp, s)
                    ids = list(s.populations["person"].ids if "person" in s.populations else s.persons.ids)
                    who = lambda v: "".join(sorted(i for i, x in zip(ids, s.calculate(v, 2025)) if x)) or "-"
                    line.append(f"esa {who('is_on_income_related_esa')} jsa {who('is_on_income_based_jsa')} comp {who('esa_includes_support_component')} HB {float(s.calculate('housing_benefit', 2025)[0]):.0f}")
                rows.append(f"E   CH {name} {tag}: {line[0]}" + (f" || REVERSED {line[1]}" if line[0] != line[1] else ""))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
