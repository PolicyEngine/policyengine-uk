"""Throwaway comparison, not for merging."""

import hashlib
import random

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.system import system

NEW = "housing_benefit_reported_capital"
HAS = NEW in system.variables
PER_YEAR = 42
UNIT = [
    "housing_benefit_assessable_capital",
    "housing_benefit_tariff_income",
    "housing_benefit_applicable_income",
    "housing_benefit_eligible",
    "housing_benefit",
    "council_tax_reduction_assessable_capital",
    "council_tax_benefit",
    "uc_assessable_capital",
    "universal_credit",
    "pension_credit_assessable_capital",
    "pension_credit",
    "income_support",
    "jsa_income",
    "esa_income",
]
HOME = ["household_net_income", "household_benefits", "gov_balance", "council_tax_reduction"]
LIMITS = [0, 5_999.99, 6_000, 6_000.01, 9_999.99, 10_000, 10_000.01, 15_999.99, 16_000, 16_000.01]
REGIONS = ["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def pence(r, top):
    return r.randint(0, top * 100) / 100


def homes(year):
    r = random.Random(year * 7 + 1)
    out = []
    for _ in range(PER_YEAR):
        fams = []
        record = r.random() < 0.5
        for _ in range(r.choice([2, 2, 3])):
            old = r.random() < 0.5
            ages = [r.choice([68, 72, 80, 85]) if old else r.choice([22, 35, 45, 58])]
            if r.random() < 0.5:
                ages.append(ages[0] - r.choice([0, 3, 9]) if ages[0] > 30 else ages[0])
            people = []
            for a in ages:
                p = {"age": a}
                if a >= 66:
                    p["state_pension"] = r.choice([0, 6_000, 9_000, 11_000, 12_000])
                    p["private_pension_income"] = r.choice([0, 1_500, 2_000, 5_000, 9_500])
                else:
                    p["employment_income"] = r.choice([0, 0, 6_000, 15_000, 30_000])
                    p["weekly_hours"] = r.choice([0, 20, 38])
                p["cash_isa_balance"] = r.choice([0, 0, pence(r, 9_000)])
                p["stocks_and_shares_isa_balance"] = r.choice([0, 0, pence(r, 9_000)])
                p["lifetime_isa_balance"] = r.choice([0, 0, pence(r, 20_000)])
                people.append(p)
            kids = [{"age": r.choice([3, 9, 14])} for _ in range(r.choice([0, 0, 1, 2]))] if not old else []
            fams.append({
                "people": people + kids,
                "unit": {
                    "would_claim_uc": r.random() < 0.3,
                    "would_claim_pc": r.random() < 0.7,
                    "would_claim_housing_benefit": True,
                    "would_claim_council_tax_reduction": True,
                    **({"benunit_reported_capital": r.choice([-1, 0, pence(r, 30_000), r.choice(LIMITS)])} if record else {}),
                },
                "entry": r.choice([r.choice(LIMITS), r.choice(LIMITS), pence(r, 30_000)]),
            })
        for f in fams:
            f["people"][0]["housing_benefit_reported"] = 1
        out.append({
            "fams": fams,
            "home": {
                "region": r.choice(REGIONS),
                "tenure_type": r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY"]),
                "rent": r.choice([5_200, 7_200, 10_000, 14_000]),
                "council_tax": r.choice([0, 900, 1_600]),
                "savings": r.choice([0, pence(r, 40_000), pence(r, 60_000)]),
                "directly_held_shares": r.choice([0, 0, pence(r, 20_000)]),
                "unit_and_investment_trusts": r.choice([0, 0, pence(r, 9_000)]),
                "owned_land": r.choice([0, 0, pence(r, 30_000)]),
                "overseas_property_value": r.choice([0, 0, 0, pence(r, 30_000)]),
            },
        })
    return out


def simulate(year, population, entered=0):
    people, units, places = {}, {}, {}
    mask = []
    for h, home in enumerate(population):
        everyone = []
        for f, fam in enumerate(home["fams"]):
            names = []
            for i, p in enumerate(fam["people"]):
                names.append(f"p{h}_{f}_{i}")
                people[names[-1]] = {k: {year: v} for k, v in p.items()}
            unit = {"members": names, **{k: {year: v} for k, v in fam["unit"].items()}}
            # Families without an entry get no key at all.
            if f < entered:
                unit[NEW] = {year: fam["entry"]}
            mask.append(f < entered)
            units[f"u{h}_{f}"] = unit
            everyone += names
        places[f"h{h}"] = {"members": everyone, **{k: {year: v} for k, v in home["home"].items()}}
    return Simulation(situation={"people": people, "benunits": units, "households": places}), np.array(mask)


def values(sim, year, names):
    return {n: np.asarray(sim.calculate(n, year)) for n in names if n in system.variables}


def one_year(year):
    pop = homes(year)
    sim, _ = simulate(year, pop)
    base = values(sim, year, UNIT + HOME)
    digest = {n: hashlib.sha256(v.tobytes()).hexdigest() for n, v in base.items()}
    info = {
        "families": len(base["housing_benefit"]),
        "HB>0": int((base["housing_benefit"] > 0).sum()),
        "UC>0": int((base["universal_credit"] > 0).sum()),
        "PC>0": int((base["pension_credit"] > 0).sum()),
        "CTR>0": int((base["council_tax_benefit"] > 0).sum()),
    }
    if not HAS:
        return digest, info
    flags = ["housing_benefit_pension_age_regulations_apply", "in_receipt_of_savings_credit_only", "in_receipt_of_guarantee_credit", "housing_benefit_on_passporting_benefit"]
    fl = {k: v.astype(bool) for k, v in values(sim, year, flags).items()}
    pens = fl[flags[0]]
    sc, gc, wp = pens & fl[flags[1]], pens & fl[flags[2]], fl[flags[3]]
    info.update(sc_only=int(sc.sum()), gc=int(gc.sum()), on_passport=int(wp.sum()), working=int((~pens).sum()))
    entry = np.array([f["entry"] for h in pop for f in h["fams"]])
    assert (np.asarray(sim.calculate(NEW, year)) == -1).all()
    for k in (1, 2, 3):
        s2, m = simulate(year, pop, k)
        got = np.asarray(s2.calculate(NEW, year))
        info[f"e{k}:others not -1"] = int((got[~m] != -1).sum())
        assert (got[m] == entry[m].astype(np.float32)).all()
        info[f"e{k}:next year not -1"] = int((np.asarray(s2.calculate(NEW, year + 1)) != -1).sum())
        after = values(s2, year, UNIT + HOME)
        cap = after[UNIT[0]].astype(float)
        want = np.where(sc, base["pension_credit_assessable_capital"], entry)
        want = np.where(gc | wp, 0, want)
        info[f"e{k}:entered"] = int(m.sum())
        info[f"e{k}:capital wrong"] = int((np.abs(cap - want)[m] > 0.004).sum())
        free = m & ~sc & ~gc & ~wp
        lim, step = np.where(pens, 10_000, 6_000), np.where(pens, 500, 250)
        tariff = np.ceil(np.round(np.maximum(0, entry - lim), 2) / step) * 52
        info[f"e{k}:tariff wrong"] = int((np.abs(after["housing_benefit_tariff_income"] - tariff)[free] > 0.01).sum())
        info[f"e{k}:over 16000 eligible"] = int((after["housing_benefit_eligible"].astype(bool) & free & (entry > 16_000)).sum())
        info[f"e{k}:at limit eligible"] = int((after["housing_benefit_eligible"].astype(bool) & free & (entry == 16_000)).sum())
        info[f"e{k}:own HB moved"] = int((after["housing_benefit"] != base["housing_benefit"])[m].sum())
        for n in UNIT:
            if n not in base:
                continue
            d = np.abs(after[n].astype(float) - base[n].astype(float))
            if (d[~m] > 0).any():
                info[f"e{k}:OTHER {n}"] = (int((d[~m] > 0).sum()), float(d[~m].max()))
            if n not in UNIT[:5] and (d[m] > 0).any():
                info[f"e{k}:own {n}"] = (int((d[m] > 0).sum()), float(d[m].max()))
    return digest, info


@pytest.mark.parametrize("first", [2015, 2019, 2023, 2027])
def test_homes(first):
    total, shas = {}, {}
    for year in range(first, first + 4):
        digest, info = one_year(year)
        for n, d in digest.items():
            shas.setdefault(n, hashlib.sha256()).update(d.encode())
        for k, v in info.items():
            if isinstance(v, tuple):
                a = total.get(k, (0, 0))
                total[k] = (a[0] + v[0], round(max(a[1], v[1]), 2))
            else:
                total[k] = total.get(k, 0) + v
    lines = [f"Y{first} homes={4 * PER_YEAR} new={HAS}"]
    lines += ["SHA " + " ".join(f"{s.hexdigest()[:10]}" for s in list(shas.values())[i : i + 9]) for i in range(0, len(shas), 9)]
    lines += [f"{k}={v}" if not k.startswith("e") else f"  {k}={v}" for k, v in total.items()]
    pytest.fail("Error: " + " | ".join(lines).replace(" | SHA", "\nError: SHA").replace(" |   e2:others", "\nError:   e2:others").replace(" |   e3:others", "\nError:   e3:others").replace(" |   e1:others", "\nError:   e1:others"), pytrace=False)


def family(savings, son, parents=None, land=0, shares=0, lisa=0):
    y = 2026
    p = {"private_pension_income": {y: 9_500}}
    b = {"parents": {"members": ["m", "f"]}, "son": {"members": ["s"], "benunit_reported_capital": {y: son}}}
    if parents is not None:
        b["parents"][NEW] = {y: parents}
    sim = Simulation(situation={
        "people": {"m": {**p, "age": {y: 80}}, "f": {**p, "age": {y: 71}},
                   "s": {"age": {y: 40}, "employment_income": {y: 30_000}, "lifetime_isa_balance": {y: lisa}}},
        "benunits": b,
        "households": {"h": {"members": ["m", "f", "s"], "region": {y: "NORTH_EAST"}, "tenure_type": {y: "RENT_FROM_COUNCIL"},
                             "rent": {y: 7_200}, "savings": {y: savings}, "owned_land": {y: land}, "directly_held_shares": {y: shares}}},
    })
    return [round(float(x), 2) for n in ("housing_benefit_assessable_capital", "housing_benefit") for x in sim.calculate(n, y)]


@pytest.mark.skipif(not HAS, reason="no input")
def test_named_cases():
    rows = {
        "land no entry": family(10_500, 0, land=10_000),
        "land 10500": family(10_500, 0, 10_500, land=10_000),
        "shares no entry": family(16_500, 10_000, shares=10_000),
        "shares 16500": family(16_500, 10_000, 16_500, shares=10_000),
        "ordinary shares 15500": family(16_500, 10_000, 15_500, shares=10_000),
        "isa no entry": family(25_000, 40_000, lisa=40_000),
        "isa 25000": family(25_000, 40_000, 25_000, lisa=40_000),
        "ordinary isa 15000": family(25_000, 40_000, 15_000, lisa=40_000),
    }
    pytest.fail("\n".join(f"Error: {k}: {v}" for k, v in rows.items()), pytrace=False)


@pytest.mark.skipif(not HAS, reason="no input")
@pytest.mark.parametrize("columns", ["both", "new only", "none"])
def test_dataset(columns):
    from policyengine_uk.data import UKSingleYearDataset

    entries = np.array([10_500.0, -1.0, 0.0])
    benunit = {"benunit_id": [1, 2, 3], "would_claim_housing_benefit": True, "would_claim_uc": False, "would_claim_pc": False}
    if columns != "none":
        benunit[NEW] = entries
    if columns == "both":
        benunit["pension_credit_reported_capital"] = entries
    ds = UKSingleYearDataset(
        person=pd.DataFrame({"person_id": [1, 2, 3, 4], "person_benunit_id": [1, 1, 2, 3], "person_household_id": 1,
                             "age": [80, 71, 40, 75], "private_pension_income": [9_500.0, 9_500, 0, 9_500], "employment_income": [0.0, 0, 30_000, 0]}),
        benunit=pd.DataFrame(benunit),
        household=pd.DataFrame({"household_id": [1], "household_weight": [1.0], "region": ["NORTH_EAST"], "tenure_type": ["RENT_FROM_COUNCIL"],
                                "rent": [7_200.0], "council_tax": [1_000.0], "savings": [20_000.0], "owned_land": [10_000.0]}),
        fiscal_year=2026,
    )
    sim = Microsimulation(dataset=ds)
    out = []
    for y in (2026, 2027, 2030, 2031, 2032, 2033):
        row = [np.round(np.asarray(sim.calculate(n, y).values, dtype=float), 2).tolist() for n in (NEW, "pension_credit_reported_capital", "housing_benefit_assessable_capital")]
        out.append(f"Error: {columns} {y}: {row}")
    pytest.fail("\n".join(out), pytrace=False)
