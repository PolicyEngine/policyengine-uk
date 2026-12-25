import math

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

RATE = "gov.lease_rent_discount_rate"
C = ["ENGLAND", "NORTHERN_IRELAND", "WALES", "SCOTLAND"]
NR, RS = "new_non_residential_lease", "new_residential_lease"
VALUE = "_rent_net_present_value"
TAXES = [
    "stamp_duty_land_tax",
    "land_transaction_tax",
    "land_and_buildings_transaction_tax",
]


def sim(rows, rate=None):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, r in enumerate(rows):
        s["people"][f"p{i}"] = {"age": {2010: 40}}
        s["benunits"][f"b{i}"] = {"members": [f"p{i}"]}
        s["households"][f"h{i}"] = {"members": [f"p{i}"], **r}
    if rate is None:
        return Simulation(situation=s)
    change = {RATE: {"2000-01-01.2040-12-31": rate}}
    return Simulation(situation=s, scenario=Scenario(parameter_changes=change))


def total(m, year):
    return sum(np.asarray(m.calculate(t, year), dtype=float) for t in TAXES)


def npv(rent, term, d):
    n = math.ceil(term)
    return math.fsum(rent * min(1, term - i + 1) / (1 + d) ** i for i in range(1, n + 1))


def bands(v, *b):
    return math.fsum(
        r * max(0, min(v, b[i + 1][0] if i + 1 < len(b) else math.inf) - t)
        for i, (t, r) in enumerate(b)
    )


def tax(country, year, home, shop):
    if country == "SCOTLAND" and year >= 2015:
        top = [(2e6, 0.02)] if year >= 2020 else []
        return bands(shop, (150e3, 0.01), *top)
    if country == "WALES" and year >= 2018:
        return bands(shop, (225e3 if year >= 2021 else 150e3, 0.01), (2e6, 0.02))
    nil = {2021: 500e3, 2023: 250e3, 2024: 250e3}.get(year, 125e3)
    top = [(5e6, 0.02)] if year >= 2016 else []
    return bands(shop, (150e3, 0.01), *top) + bands(home, (nil, 0.01))


@pytest.mark.parametrize("rate", [None, 0, 1e-16, 1e-12, 1e-7, 0.05, 1])
def test_grid(rate):
    d = 0.035 if rate is None else rate
    rows, want = [], {}
    cases = [
        (rent, term, kind)
        for rent in (-40_000, 0, 24_000, 40_000, 250_000, 3e6)
        for term in (-2, 0, 0.5, 1, 7.5, 10, 99)
        for kind in "HSB"
    ]
    years = [2013, 2014, 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024]
    years += [2025, 2026, 2030]
    for year in years:
        rows, want = [], []
        for c in C:
            for rent, term, kind in cases:
                r = {"country": {year: c}}
                home = shop = 0
                if kind in "HB":
                    r |= {"rent": {year: rent}, f"{RS}_term": {year: term}}
                    home = npv(rent, max(term, 0), d)
                if kind in "SB":
                    r["non_residential_rent"] = {year: rent}
                    r[f"{NR}_term"] = {year: term}
                    shop = npv(rent, max(term, 0), d)
                rows.append(r)
                want.append(tax(c, year, home, shop))
        got = total(sim(rows, rate), year)
        np.testing.assert_allclose(got, want, rtol=2e-6, atol=0.02, err_msg=str(year))


def test_exact_limits_and_reports_beside_others():
    limits = [0, 125e3, 150e3, 150_001, 225e3, 225_100, 2e6, 2_000_100, 5e6, 5_000_100]
    rows, want = [], []
    for c in C:
        for v in limits:
            for kind, k in ((NR, 1), (RS, 0)):
                rows.append({"country": {2026: c}, f"{kind}{VALUE}_reported": {2026: v}})
                want.append(tax(c, 2026, 0 if k else v, v if k else 0))
        for v in (-1, -4, -0.01):
            rows.append(
                {
                    "country": {2026: c},
                    "non_residential_rent": {2026: 40_000},
                    f"{NR}_term": {2026: 10},
                    f"{NR}{VALUE}_reported": {2026: v},
                }
            )
            want.append(tax(c, 2026, 0, npv(40_000, 10, 0.035)))
        rows.append({"country": {2026: c}, "non_residential_rent": {2026: 9e6}})
        want.append(0)
    m = sim(rows)
    np.testing.assert_allclose(total(m, 2026), want, rtol=1e-6, atol=0.01)
    assert np.all(total(m, 2027) == 0) and np.all(total(m, 2025) == 0)
    # A reform to the rate leaves reported values alone.
    m = sim(rows, 0.05)
    reported = [f"{NR}_term" not in r for r in rows]
    np.testing.assert_allclose(
        total(m, 2026)[reported], np.array(want)[reported], rtol=1e-6, atol=0.01
    )


def test_show_the_reviewers_households():
    out = []
    for name in (f"{NR}{VALUE}_reported", f"{RS}{VALUE}_reported"):
        for v in (484_726.33, 332_664.21):
            m = sim([{"country": {2026: c}, name: {2026: v}} for c in C])
            out.append(f"{name} {v}: {[round(float(x), 2) for x in total(m, 2026)]}")
    shop = {"non_residential_rent": {2026: 40_000}, f"{NR}_term": {2026: 10}}
    for rate in (0.035, 0, 1e-12, 1e-16):
        m = sim([{"country": {2026: c}, **shop} for c in C], rate)
        value = m.calculate(f"{NR}{VALUE}", 2026)
        out.append(
            f"rate {rate}: value {float(value[0]):.2f} "
            f"{[round(float(x), 2) for x in total(m, 2026)]}"
        )
    raise AssertionError(" @@ ".join(out)[:380] + "\nE   " + "\nE   ".join(out))
