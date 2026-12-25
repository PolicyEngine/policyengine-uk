"""Throwaway reader's test: prints tables. Not for merging."""

import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation

REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
LTT = ["land_transaction_tax", "expected_ltt", "ltt_liable", "ltt_on_transactions", "ltt_on_residential_property_transactions", "ltt_on_non_residential_property_transactions", "ltt_on_rent", "ltt_on_residential_property_rent", "ltt_on_non_residential_property_rent"]
REST = ["stamp_duty_land_tax", "expected_sdlt", "land_and_buildings_transaction_tax", "expected_lbtt", "gov_tax", "household_tax", "household_net_income"]


def make(year, n=600):
    r = np.random.default_rng(year)
    price = [0, 0, -1, 1, 39_999, 40_000, 125_000, 145_000, 150_000, 180_000, 180_001, 225_000, 250_000, 400_000, 750_000, 1_500_000, 2_000_000]
    ppl, bus, hhs = {}, {}, {}
    for h in range(n):
        names = []
        for f in range(1 + h % 2):
            mem = [f"h{h}f{f}a{a}" for a in range(1 + (h // 2) % 2)]
            for k in mem:
                ppl[k] = {"age": {year: 40}, "employment_income": {year: 30_000.0}}
            bus[f"h{h}f{f}"] = {"members": mem}
            names += mem
        x = {"region": REGIONS[h % 4], "main_residential_property_purchased": float(r.choice(price)), "additional_residential_property_purchased": float(r.choice(price)), "non_residential_property_purchased": float(r.choice(price)), "main_residential_property_purchased_is_first_home": bool(r.random() < 0.3), "rent": float(r.choice([0, 9000, 200_000])), "non_residential_rent": float(r.choice([0, 9000, 150_000, 200_000, 3_000_000])), "cumulative_residential_rent": 0.0, "cumulative_non_residential_rent": float(r.choice([0, 100_000, 5_000_000]))}
        hhs[f"h{h}"] = {"members": names, **{k: {year: v} for k, v in x.items()}}
    return {"people": ppl, "benunits": bus, "households": hhs}


def cell(sit, year, n, reform):
    s = Simulation(situation=sit, **({"reform": reform} if reform else {}))
    try:
        v = np.asarray(s.calculate(n, year), dtype=float)
    except Exception as e:
        return f"ERR:{type(e).__name__}"
    return f"{v.sum():.0f}/{zlib.crc32(np.round(v, 1).astype(np.float32).tobytes()) & 0xFFFF:04x}"


Y = [2003, 2010, 2014, 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2028, 2030]


@pytest.mark.parametrize("part", [0, 1, 2, 3])
def test_years(part):
    rows = []
    for year in Y[part::4]:
        sit = make(year)
        rows.append(f"LTT {year} " + " ".join(cell(sit, year, n, None) for n in LTT))
        if year >= 2015:
            rows.append(f"ALL {year} " + " ".join(cell(sit, year, n, None) for n in REST))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def test_reform():
    rows = []
    for year, ref in ((2017, {"gov.hmrc.stamp_duty.applies_in_wales": {"2015-01-01.2035-12-31": False}}), (2019, {"gov.hmrc.stamp_duty.applies_in_wales": {"2015-01-01.2035-12-31": True}}), (2025, {"gov.wra.land_transaction_tax.residential_lease_rent_exempt": {"2015-01-01.2035-12-31": False}}), (2017, {"gov.wra.land_transaction_tax.residential_lease_rent_exempt": {"2015-01-01.2035-12-31": False}})):
        rows.append(f"REF {year} {list(ref)[0][-28:]} " + " ".join(cell(make(year, 200), year, n, ref) for n in LTT + REST[:2]))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
