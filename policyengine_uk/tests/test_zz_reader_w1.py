"""Throwaway reader's test: prints tables. Not for merging."""

import zlib

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

V = "carers_allowance_supplement"
HAS = V in CountryTaxBenefitSystem().variables
REGIONS = ["LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND", "SCOTLAND", "SCOTLAND"]
# Published half-years typed from Social Security Scotland's figures.
PUB = {2018: (221, 221), 2019: (226.2, 226.2), 2020: (460.2, 230.1), 2021: (231.4, 462.8), 2022: (245.7, 245.7), 2023: (270.5, 270.5), 2024: (288.6, 288.6), 2025: (293.5, 293.5), 2026: (304.65, 304.65)}
OUT = ["household_net_income", "hbai_household_net_income", "household_benefits", "gov_spending", "gov_tax", "income_tax", "universal_credit", "pension_credit", "housing_benefit", "council_tax_benefit", "tax_free_childcare", "child_benefit", "working_tax_credit", "child_tax_credit"]


def draw(year, n, seed=5):
    r = np.random.default_rng(seed + year)
    ppl, bus, hhs = {}, {}, {}
    for h in range(n):
        names = []
        for f in range(1 + int(r.random() < 0.3)):
            mem = []
            for a in range(1 + int(r.random() < 0.5)):
                k = f"h{h}f{f}a{a}"
                p = {
                    "age": int(r.choice([17, 19, 30, 45, 60, 66, 70, 85])),
                    "care_hours": float(r.choice([0, 34, 35, 40, 60])),
                    "employment_income": float(r.choice([0, 0, 0, 5000, 6000, 10_000, 30_000, 99_800, -1])),
                    "self_employment_income": float(r.choice([0, 0, 0, -5000, 4000])),
                    "private_pension_income": float(r.choice([0, 0, 9000, 14_000, 48_000])),
                }
                if p["age"] >= 66:
                    p["state_pension"] = float(r.choice([0, 1000, 4000, 9000]))
                q = r.random()
                if q < 0.08:
                    p["carers_allowance"] = float(r.choice([0, 1, 500, -10]))
                ppl[k] = p
                mem.append(k)
            for c in range(int(r.integers(0, 3))):
                k = f"h{h}f{f}c{c}"
                ppl[k] = {"age": int(r.integers(0, 16))}
                mem.append(k)
            bus[f"h{h}f{f}"] = {"members": mem, "would_claim_uc": bool(r.random() < 0.7)}
            names += mem
        hhs[f"h{h}"] = {"members": names, "region": str(r.choice(REGIONS)), "tenure_type": str(r.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"])), "rent": float(r.choice([0, 5000, 9000])), "council_tax": 1500.0}
    return ppl, bus, hhs


def sim(d, year, extra=None, reform=None):
    def w(g):
        return {k: {a: (b if a == "members" else {year: b}) for a, b in v.items()} for k, v in g.items()}

    ppl, bus, hhs = d
    ppl = {k: {**v, **(extra or {})} for k, v in ppl.items()}
    return Simulation(situation={"people": w(ppl), "benunits": w(bus), "households": w(hhs)}, **({"reform": reform} if reform else {}))


def vals(s, year):
    return {n: np.asarray(s.calculate(n, year), dtype=float) for n in OUT}


def dig(v):
    c = 0
    for n in OUT:
        c = zlib.crc32(np.round(v[n], 1).astype(np.float32).tobytes(), c)
    return f"{c:08x} net {v['household_net_income'].sum():.0f}"


@pytest.mark.parametrize("part", [0, 1, 2])
def test_mix(part):
    rows = []
    for year in range(2015, 2031)[part::3]:
        d = draw(year, 260)
        s = sim(d, year)
        now = vals(s, year)
        if not HAS:
            rows.append(f"MIX {year} {dig(now)}")
            continue
        zero = vals(sim(d, year, {V: 0.0}), year)
        sup = np.asarray(s.calculate(V, year), dtype=float)
        ca = np.asarray(s.calculate("carers_allowance", year))
        csp = np.asarray(s.calculate("carer_support_payment", year))
        scs = np.asarray(s.calculate("scottish_carer_supplement", year))
        reg = [d[2][k.split("f")[0]]["region"] for k in d[0]]
        scot = np.array([x == "SCOTLAND" for x in reg])
        a, b = PUB.get(year, (0, 0))
        exp = np.where(scot & ((ca > 0) | ((csp > 0) & (year >= 2024))), a + b, 0) if year < 2026 else np.where(scot & (ca > 0) & (scs <= 0), a + b, 0)
        off = np.abs(sup - exp) > 0.01
        hh = np.asarray(s.populations["household"].sum(sup)) if False else None
        idx = {h: i for i, h in enumerate(d[2])}
        hsup = np.zeros(len(idx))
        for k, x in zip(d[0], sup):
            hsup[idx[k.split("f")[0]]] += x
        dn = now["household_net_income"] - zero["household_net_income"]
        moved = [n for n in OUT if np.abs(now[n] - zero[n]).max() > 0.05]
        taxed = np.asarray(s.calculate("income_tax", year))
        rows.append(f"MIX {year} zero:{dig(zero)} | paid {int((sup > 0).sum())} (couples both, {int((hsup > a + b + 1).sum())} homes) off {int(off.sum())} | net change min {dn.min():.2f} max {dn.max():.2f}, not equal to payment {int((np.abs(dn - hsup) > 0.05).sum())} | moved {','.join(moved)} | paid & pays income tax {int(((sup > 0) & (taxed > 0)).sum())}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def one(year, region="SCOTLAND", reform=None, extra=None, **p):
    return sim(({"h0f0a0": {"age": 40, "care_hours": 40.0, **p}}, {"b": {"members": ["h0f0a0"]}}, {"h0": {"members": ["h0f0a0"], "region": region}}), year, extra, reform)


def test_tax():
    rows = []
    for year in (2018, 2019, 2022, 2025):
        for p in ({"employment_income": 6000.0 if year < 2022 else 10_000.0}, {"employment_income": 6000.0, "private_pension_income": 20_000.0}, {"private_pension_income": 60_000.0}):
            s = one(year, **p)
            ca = s.calculate("carers_allowance", year)[0]
            cs = s.calculate("carer_support_payment", year)[0]
            sup = float(s.calculate(V, year)[0]) if HAS else 0
            t = s.calculate("income_tax", year)[0]
            ss = float(s.calculate("social_security_income", year)[0])
            law = one(year, social_security_income=ss + sum(PUB[year]), **p).calculate("income_tax", year)[0]
            rows.append(f"TAX {year} {p} CA {ca:.2f} CSP {cs:.2f} sup {sup:.2f} net {s.calculate('household_net_income', year)[0]:.2f} income tax {t:.2f}; with the payment taxed {law:.2f}: {law - t:.2f} more")
    if HAS:
        G = "gov.social_security_scotland."
        s = one(2025, reform={G + "carers_allowance_supplement.amount": {"2025-01-01.2035-12-31": 500}})
        rows.append(f"REF 2025 amount 500: {s.calculate(V, 2025)[0]:.2f}")
        s = one(2026, reform={G + "carer_support_payment.supplement": {"2026-01-01.2035-12-31": 0}})
        rows.append(f"REF 2026 weekly supplement 0: {s.calculate(V, 2026)[0]:.2f} csp {s.calculate('carer_support_payment', 2026)[0]:.2f}")
        for y, p in ((2023, {"carer_support_payment": 1500.0, "carers_allowance": 0.0}), (2027, {"carers_allowance": 4000.0, "scottish_carer_supplement": 0.0}), (2030, {"carers_allowance": 4000.0, "scottish_carer_supplement": 0.0}), (2025, {"employment_income": 10_192.0}), (2025, {"employment_income": 10_193.0}), (2025, {"employment_income": 10_300.0})):
            s = one(y, **p)
            rows.append(f"ONE {y} {p}: {s.calculate(V, y)[0]:.2f} (CSP {s.calculate('carer_support_payment', y)[0]:.2f})")
        A = CountryTaxBenefitSystem().parameters.gov.social_security_scotland.carers_allowance_supplement.amount
        rows.append("AMT " + " ".join(f"{y}:{A(f'{y}-04-01'):.2f}/{A(f'{y}-10-01'):.2f}" for y in range(2018, 2032)) + f" before {A('2018-03-31')}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
