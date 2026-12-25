"""Throwaway reader's test: prints a table and fails on purpose. Not for merging."""

import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation

REGIONS = ["LONDON", "SOUTH_WEST", "WALES", "SCOTLAND", "SCOTLAND", "NORTHERN_IRELAND"]
OUT = ["household_net_income", "gov_spending", "household_benefits", "hbai_household_net_income", "state_pension", "pension_credit", "savings_credit", "universal_credit", "housing_benefit", "council_tax_benefit", "income_tax", "carers_allowance", "carer_support_payment", "scottish_carer_supplement", "pre_budget_change_household_net_income", "oxford_council_tax_reduction"]


def draw(year, n, seed):
    r = np.random.default_rng(seed * 100 + year)
    ppl, bus, hhs = {}, {}, {}
    pick = lambda *a: a[int(r.integers(0, len(a)))]
    for h in range(n):
        names = []
        for f in range(1 + int(r.random() < 0.4)):
            old = r.random() < 0.6
            mem = []
            for a in range(1 + int(r.random() < 0.5)):
                k = f"h{h}f{f}a{a}"
                p = {"age": int(r.integers(64, 93)) if old else int(r.integers(18, 64)), "is_claimant_or_partner": True}
                p["employment_income"] = float(pick(0, 0, 0, 204 * 52, 204 * 52 + 1, 192 * 52, 605 * 52, 13_000, 31_000))
                p["self_employment_income"] = float(pick(0, 0, 0, -4000, 6000))
                p["savings_interest_income"] = float(pick(0, 0, 300, 2000))
                p["weekly_hours"] = float(pick(0, 15, 16, 35))
                if old:
                    p["state_pension_reported"] = float(pick(0, 0, 86.45 * 52, 200 * 52, 241.3 * 52, 300 * 52))
                    p["private_pension_income"] = float(pick(0, 0, 1000, 9000))
                if r.random() < 0.35:
                    p["care_hours"] = float(pick(34, 35, 50))
                    p["would_claim_carers_allowance"] = True
                if r.random() < 0.15:
                    p.update({"attendance_allowance": 3900.0} if old else {"pip_dl_category": "STANDARD"})
                ppl[k] = p
                mem.append(k)
            for c in range(0 if old else int(r.integers(0, 3))):
                k = f"h{h}f{f}c{c}"
                ppl[k] = {"age": int(r.integers(0, 16)), "is_claimant_or_partner": False}
                mem.append(k)
            bus[f"h{h}f{f}"] = {"members": mem, "claims_all_entitled_benefits": bool(r.random() < 0.7)}
            names += mem
        region = str(pick(*REGIONS))
        hhs[f"h{h}"] = {"members": names, "region": region, "tenure_type": str(pick("RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE")), "rent": float(pick(0, 5000, 9000)), "council_tax": 1500.0, "savings": float(pick(0, 9999, 10_000, 16_001))}
        if region == "SOUTH_WEST" and r.random() < 0.5:
            hhs[f"h{h}"].update(region="SOUTH_EAST", local_authority="OXFORD")
    return ppl, bus, hhs


def sim(d, year, extra=None, reform=None):
    x = extra or {}
    g3 = [{k: {**v, **x.get(k, {})} for k, v in g.items()} for g in d]
    w = lambda g: {k: {a: (b if a == "members" else {year: b}) for a, b in v.items()} for k, v in g.items()}
    return Simulation(situation=dict(zip(("people", "benunits", "households"), map(w, g3))), **({"reform": reform} if reform else {}))


REF = {"none": None, "gc": {"gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE": {"2015-01-01.2035-12-31": 260}}, "sp": {"gov.contrib.abolish_state_pension": {"2015-01-01.2035-12-31": True}}}


@pytest.mark.parametrize("part", [0, 1, 2, 3])
def test_default(part):
    rows = []
    for year in [2015, 2016, 2018, 2020, 2022, 2024, 2025, 2026, 2027, 2028, 2030, 2033][part::4]:
        for rn, rf in REF.items():
            if rn != "none" and year not in (2016, 2026, 2030):
                continue
            s, crc, cells = sim(draw(year, 90, 7), year, reform=rf), 0, []
            for n in OUT:
                v = np.asarray(s.calculate(n, year))
                crc = zlib.crc32(np.round(v, 2).astype(np.float32).tobytes(), crc)
                cells.append(f"{v.sum():.0f}")
            rows.append(f"DEF {year} {rn} {crc:08x} " + " ".join(cells))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
