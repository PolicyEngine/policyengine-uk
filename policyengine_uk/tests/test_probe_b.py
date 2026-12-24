"""Throwaway figures for a review, not for merging."""
import random
from fractions import Fraction as F

import numpy as np
import pytest

from policyengine_uk import Simulation


def sim(homes, year, reform=None):
    """homes: (household inputs, [(people, benunit inputs), ...])"""
    P, B, H = {}, {}, {}
    for h, (hh, fams) in enumerate(homes):
        mem = []
        for b, (people, bu) in enumerate(fams):
            names = []
            for i, p in enumerate(people):
                n = f"h{h}b{b}p{i}"
                names.append(n)
                P[n] = {k: {year: v} for k, v in p.items()}
                if b == 0 and i == 0:
                    P[n]["is_household_head"] = {year: True}
            mem += names
            B[f"h{h}b{b}"] = {"members": names, **{k: {year: v} for k, v in bu.items()}}
            if b:
                B[f"h{h}b{b}"].setdefault("liable_for_share_of_household_rent", {year: True})
        H[f"h{h}"] = {"members": mem, **{k: {year: v} for k, v in hh.items()}}
    kw = {"reform": reform} if reform else {}
    return Simulation(situation={"people": P, "benunits": B, "households": H}, **kw)


def hh(country, bill, band="D", la=None, **k):
    d = dict(country=country, council_tax=bill, council_tax_band=band, savings=0,
             rent=18_000, tenure_type="RENT_PRIVATELY", **k)
    if country == "ENGLAND":
        d["local_authority"] = la or "MAIDSTONE"
    else:
        d["region"] = country
    return d


NO = dict(would_claim_uc=False, would_claim_pc=False)
CLAIM = dict(NO, would_claim_council_tax_reduction=True)


def show(s, year, *names):
    out = []
    for n in names:
        try:
            out.append(n[-46:] + " " + " ".join(f"{x:.8g}" for x in np.asarray(s.calculate(n, year)).astype(float)))
        except Exception as e:
            out.append(n + " ERR " + repr(e)[:150])
    return out


CTR, CTB = "council_tax_reduction", "council_tax_benefit"
SIMU = "simulated_council_tax_reduction_benunit"


def test_reviewer():
    out = []
    one = (hh("SCOTLAND", 1500.14, "E"), [([{"age": 40}], dict(CLAIM, council_tax_reduction_working_age_applicable_income=17215.28))])
    p2 = (hh("SCOTLAND", 1950, "F"), [([{"age": 40}], dict(CLAIM, council_tax_reduction_working_age_applicable_income=341.80 * 52))])
    welsh = (hh("WALES", 1125, "E"), [([{"age": 40}], dict(CLAIM, council_tax_reduction_working_age_applicable_amount=4968.6, council_tax_reduction_working_age_applicable_income=10593.6))])
    for y, pay in ((2026, "household_energy_payment"), (2022, "ebr_council_tax_rebate")):
        out += [str(y)] + show(sim([one, p2, welsh], y), y, CTR, pay)
    pen = lambda inc, **k: ([{"age": 75}], dict(CLAIM, council_tax_reduction_applicable_amount=13312, council_tax_reduction_applicable_income=inc, **k))
    rep = lambda r: ([{"age": 40, "council_tax_benefit_reported": r}], dict(NO))
    homes = [
        (hh("ENGLAND", 2250.06), [pen(17062.10), rep(1400), rep(1400)]),
        (hh("ENGLAND", 2250.04), [pen(18937.10), rep(1400)]),
        (hh("ENGLAND", 2250.06), [([{"age": 75, "employment_income": 40000}], dict(CLAIM)), rep(1400), rep(1400)]),
        (hh("ENGLAND", 2250.06), [pen(0), rep(1400), rep(1400)]),
        (hh("ENGLAND", 1800), [([{"age": 75, "employment_income": 40000}], dict(NO)), rep(1500)]),
        (hh("ENGLAND", 1800), [([{"age": 75, "employment_income": 40000}], dict(NO)), rep(600)]),
        (hh("ENGLAND", 1800), [([{"age": 75, "employment_income": 40000}], dict(NO)), ([{"age": 20, "council_tax_benefit_reported": 1500, "in_FE": True}], dict(NO))]),
        (hh("ENGLAND", 0), [pen(0), rep(1400)]),
    ]
    out += show(sim(homes, 2026), 2026, SIMU, CTB, CTR)
    pytest.fail("\n".join(out))


def test_body():
    out = []
    w = {"age": 40, "employment_income": 12000, "hours_worked": 18 * 52}
    cl = {"would_claim_council_tax_reduction": True, "would_claim_uc": False}
    s = sim([(hh("SCOTLAND", 2600, "F"), [([w, dict(w)], cl)])], 2026)
    out += show(s, 2026, CTR, "household_energy_payment", "council_tax_reduction_working_age_applicable_amount", "council_tax_reduction_working_age_applicable_income")
    aa = "council_tax_reduction_applicable_amount"
    couple = [{"age": 75}, {"age": 75}]
    s = sim([(hh("SCOTLAND", 1000, "H"), [(couple, dict(CLAIM))]), (hh("SCOTLAND", 1000, "H"), [([{"age": 67}, {"age": 67}], dict(CLAIM))])], 2026)
    out += show(s, 2026, aa)
    a = float(s.calculate(aa, 2026)[0])
    for band, c in dict(E=1.075, F=1.125, G=1.175, H=1.225).items():
        lim = 0.2 * (479 * 52 - a) * c
        best = []
        for bill in (lim * 0.97, lim * 1.03):
            hs = [(hh("SCOTLAND", round(bill, 2), band), [(couple, dict(CLAIM, council_tax_reduction_applicable_income=float(i)))]) for i in range(19000, 31000, 100)]
            t = sim(hs, 2026)
            L = round(bill, 2)
            got = np.asarray(t.calculate(CTR, 2026))
            old = np.maximum(0, L - 0.2 * np.maximum(0, np.arange(19000, 31000, 100) - a))
            best.append(f"{L}: max gain {float((got - old).max()):.2f}")
        out.append(f"band {band} limit {lim:.2f} " + " ; ".join(best))
    pytest.fail("\n".join(out))


def test_newham():
    out = []
    rng = random.Random(3)
    bills = [rng.randint(80000, 300000) / 100 for _ in range(400)]
    homes = [(hh("ENGLAND", b, la="NEWHAM"), [
        ([{"age": 75}], dict(CLAIM, council_tax_reduction_applicable_amount=13312, council_tax_reduction_applicable_income=0)),
        ([{"age": 40, "in_HE": True}], dict(CLAIM, newham_council_tax_reduction=500))]) for b in bills]
    for y in (2025, 2026):
        s = sim(homes, y)
        a = np.asarray(s.calculate(SIMU, y)).reshape(-1, 2)
        sh = np.asarray(s.calculate("council_tax_reduction_joint_liability_share", y)).reshape(-1, 2)
        r = a[:, 1]
        out.append(f"{y} shares {sh[0]} first {a[0]} bill {bills[0]}; second family above nil {int((r > 0).sum())} of 400, largest {r.max():.3g}, dtype {a.dtype}")
        ctb = np.asarray(s.calculate(CTB, y)).reshape(-1, 2)[:, 1]
        out.append(f"benefit above nil {int((ctb > 0).sum())}")
    pytest.fail("\n".join(out))


DIV = dict(E=F("1.075"), F=F("1.125"), G=F("1.175"), H=F("1.225"))


def test_sweep():
    """Independent draw: entered amounts, one to six people liable, six years, two rates."""
    out = []
    for y, country, rate in [(2018, "SCOTLAND", 5), (2021, "SCOTLAND", 5), (2022, "WALES", 5), (2024, "ENGLAND", 5), (2026, "SCOTLAND", 5), (2030, "SCOTLAND", 5), (2026, "SCOTLAND", 4), (2026, "WALES", 4), (2026, "ENGLAND", 4)]:
        rng = random.Random(f"{y}{country}{rate}")
        homes, want = [], []
        while len(homes) < 250:
            n = rng.choice([1, 2, 3, 4, 5, 6])
            band = rng.choice("EFGH")
            bill = rng.randint(50000, 900000)
            ded = rng.choice([0, 0, rng.randint(100, 40000)])
            app = rng.randint(400000, 2500000)
            A = F(bill, 100) / n
            d = F(ded, 100) / n
            thr = F(321 * 52)
            sep = A - A / DIV[band] - d
            k = rng.choice(["o", "s"]) if country == "SCOTLAND" else "o"
            top, lim = (sep, thr) if k == "s" else (A - d, F(app, 100))
            if top <= 0:
                continue
            inc = round((lim + (top - F(rng.randint(-200, 1200), 100000)) * rate) * 100)
            i = F(inc, 100)
            o = A - d - max(0, i - F(app, 100)) / rate
            s = sep - max(0, i - thr) / rate if country == "SCOTLAND" else 0
            aw = max(F(0), o, F(s))
            want.append(aw if aw >= F(1, 200) else F(0))
            wa = "" if country == "ENGLAND" else "working_age_"
            first = dict(CLAIM)
            first[f"council_tax_reduction_{wa}applicable_amount"] = app / 100
            first[f"council_tax_reduction_{wa}applicable_income"] = inc / 100
            first["council_tax_reduction_non_dep_deductions"] = ded / 100 / n
            fams = [([{"age": 75 if country == "ENGLAND" else 40}], first)] + [([{"age": 41}], dict(NO, would_claim_council_tax_reduction=False)) for _ in range(n - 1)]
            homes.append((hh(country, bill / 100, band), fams))
        ref = None
        if rate == 4:
            r = {"SCOTLAND": "scotland.council_tax_reduction", "WALES": "wales.council_tax_reduction", "ENGLAND": "england.council_tax_reduction.pensioners"}[country]
            ref = {f"gov.local_authorities.{r}.means_test.withdrawal_rate": {"2026-01-01.2030-12-31": 0.25}}
        t = sim(homes, y, ref)
        got = np.asarray(t.calculate(CTR, y)).astype(float)
        w = np.array([float(x) for x in want])
        bad = ((got > 0) != (w > 0)) | (abs(got - w) > 2e-6 * np.maximum(1, w))
        out.append(f"{y} {country} 1/{rate}: homes {len(w)} nil {int((w == 0).sum())} small {int(((w > 0) & (w < 0.02)).sum())} wrong {int(bad.sum())} " + "; ".join(f"{got[j]:.8f} v {w[j]:.8f} bill {homes[j][0]['council_tax']} n {len(homes[j][1])}" for j in np.where(bad)[0][:3]))
    pytest.fail("\n".join(out))
