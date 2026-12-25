"""Throwaway reader's test: prints tables. Not for merging."""

import zlib
from decimal import ROUND_FLOOR, Decimal as D

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

SYS = CountryTaxBenefitSystem()
HAS = {n for n in ("pre_transfer_dla_weekly", "uc_young_adult_housing_costs_excluded", "foster_parent_work_agreed_for_free_hours") if n in SYS.variables}
REGIONS = ["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTHERN_IRELAND"]
CAT = ["NONE", "STANDARD", "ENHANCED"]


def birth(year, age, month):
    return (year - age - (month > 9)) * 10000 + month * 100 + 15


def draw(year, n, seed, young=False, foster=False):
    r = np.random.default_rng(seed + year)
    ppl, bus, hhs = {}, {}, {}
    for h in range(n):
        names = []
        for f in range(1 + int(r.random() < 0.25)):
            adults = 1 + int(r.random() < 0.5)
            kids = int(r.integers(0, 3)) if not foster else int(r.integers(1, 4))
            mem = []
            for a in range(adults):
                k = f"h{h}f{f}a{a}"
                pay = float(r.choice([0, 0, 1000, 9000, 12_000, 30_000, 60_000, 100_000, 100_001, 130_000]))
                p = {
                    "age": int(r.integers(16, 25)) if young else int(r.choice([19, 25, 38, 50, 67, 80])),
                    "employment_income": pay,
                    "self_employment_income": float(r.choice([0, 0, 0, -5000, 7000])),
                    "is_claimant_or_partner": True,
                    "is_parent": kids > 0,
                }
                if not young and r.random() < 0.4:
                    p["pip_dl_category"] = str(r.choice(CAT))
                    p["pip_m_category"] = str(r.choice(CAT))
                if foster and r.random() < 0.2:
                    p["uc_limited_capability_for_WRA"] = True
                ppl[k] = p
                mem.append(k)
            for c in range(kids):
                k = f"h{h}f{f}c{c}"
                age = int(r.integers(0, 5)) if foster else int(r.integers(0, 17))
                p = {"age": age, "date_of_birth": birth(year, age, int(r.integers(1, 13))), "is_claimant_or_partner": False}
                if foster and r.random() < 0.6:
                    p["is_looked_after_by_local_authority"] = True
                ppl[k] = p
                mem.append(k)
            bus[f"h{h}f{f}"] = {"members": mem, "would_claim_uc": bool(r.random() < 0.8)}
            names += mem
        hhs[f"h{h}"] = {
            "members": names,
            "region": str(r.choice(REGIONS)),
            "tenure_type": str(r.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT", "RENT_FROM_HA"])),
            "rent": float(r.choice([0, 4000, 9000])),
            "council_tax": 1500.0,
        }
    return ppl, bus, hhs


def sim(d, year, extra=None, reform=None):
    def w(g):
        return {k: {a: (b if a == "members" else {year: b}) for a, b in v.items()} for k, v in g.items()}

    ppl, bus, hhs = d
    x = extra or {}
    ppl = {k: {**v, **x.get(k, {})} for k, v in ppl.items()}
    bus = {k: {**v, **x.get(k, {})} for k, v in bus.items()}
    return Simulation(situation={"people": w(ppl), "benunits": w(bus), "households": w(hhs)}, **({"reform": reform} if reform else {}))


OUT = ["household_net_income", "gov_spending", "household_benefits", "hbai_household_net_income", "universal_credit", "uc_housing_costs_element", "housing_benefit", "extended_childcare_entitlement", "universal_childcare_entitlement", "tax_free_childcare", "income_tax", "council_tax_benefit"]


def digest(s, year):
    cells, crc = [], 0
    for n in OUT:
        v = np.asarray(s.calculate(n, year))
        crc = zlib.crc32(np.round(v, 2).astype(np.float32).tobytes(), crc)
        cells.append(f"{v.sum():.2f}")
    return f"{crc:08x} " + " ".join(cells)



def test_low():
    rows = []
    for year in (2017, 2018):
        for reg in ("LONDON", "NORTHERN_IRELAND", "WALES", "SCOTLAND"):
            for ten in ("RENT_FROM_COUNCIL", "RENT_PRIVATELY"):
                for pay in (0, 3000, 8000):
                    s = []
                    for fl in (False, True):
                        q = sim(({"p": {"age": 20, "employment_income": pay}, "k": {"age": 45, "employment_income": 9000}}, {"b": {"members": ["p"], "would_claim_uc": True, "uc_young_adult_housing_costs_excluded": fl}, "c": {"members": ["k"], "would_claim_uc": True}}, {"h": {"members": ["p", "k"], "region": reg, "tenure_type": ten, "rent": 5000.0}}), year)
                        s.append("%.0f+%.0f/%.0f" % (q.calculate("uc_housing_costs_element", year)[0], q.calculate("uc_housing_costs_element", year)[1], q.calculate("universal_credit", year)[0]))
                    rows.append(f"LOW {year} {reg[:8]} {ten[10:]} {pay}: {s[0]} -> {s[1]}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
