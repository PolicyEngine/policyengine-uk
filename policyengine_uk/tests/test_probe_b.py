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




def test_edge():
    """Reports that add up to exactly the bill, with someone who may be a student."""
    out = []
    rng = random.Random(5)
    homes, bills = [], []
    for _ in range(300):
        bill = rng.randint(120000, 300000)
        a = rng.randint(bill // 2, bill * 9 // 10)
        homes.append((hh("ENGLAND", bill / 100), [
            ([{"age": 75}], dict(CLAIM, council_tax_reduction_applicable_amount=13312, council_tax_reduction_applicable_income=60000)),
            ([{"age": 40, "council_tax_benefit_reported": a / 100}], dict(NO)),
            ([{"age": 25, "in_FE": True, "council_tax_benefit_reported": (bill - a) / 100}], dict(NO))]))
        bills.append(bill / 100)
    s = sim(homes, 2026)
    got = np.asarray(s.calculate(CTR, 2026))
    short = np.array(bills) - got
    out.append(f"nil claim: homes cut {int((short > 0.01).sum())} of 300, most {short.max():.2f}, e.g. {bills[int(short.argmax())]} {got[int(short.argmax())]}")
    for h in homes:
        h[1][0][1]["council_tax_reduction_applicable_income"] = 0
        b = h[0]["council_tax"] = 3 * round(h[0]["council_tax"] / 3, 2)
        third = round(b / 3, 2)
        r = round(b - third, 2)
        h[1][1][0][0]["council_tax_benefit_reported"] = round(r * 0.8, 2)
        h[1][2][0][0]["council_tax_benefit_reported"] = round(r - round(r * 0.8, 2), 2)
    s = sim(homes, 2026)
    got = np.asarray(s.calculate(CTR, 2026))
    short = np.array([h[0]["council_tax"] for h in homes]) - got
    out.append(f"paying claim: homes cut {int((short > 0.01).sum())} of 300, most {short.max():.2f}")
    pytest.fail("\n".join(out))


def draw(rng):
    country = rng.choice(["ENGLAND"] * 4 + ["SCOTLAND", "WALES", "NORTHERN_IRELAND"])
    la = rng.choice(["MAIDSTONE", "MAIDSTONE", "NEWHAM", "MERTON", "OXFORD", "WESTMINSTER", "KINGSTON_UPON_THAMES"])
    bill = rng.choice([0, 0.01, 1800, rng.randint(50000, 400000) / 100, rng.randint(50000, 400000) / 100])
    fams = []
    for i in range(rng.choice([1, 2, 2, 3, 3, 4])):
        age = rng.choice([70, 75, 40, 40, 25, 20])
        p = {"age": age, "council_tax_benefit_reported": rng.choice([0, 0, 0.01, 500, 900, 1400, rng.randint(0, 300000) / 100, round(bill * 0.4, 2), round(bill * 0.6, 2)])}
        st = rng.random()
        if age < 41 and st < 0.2:
            p["in_FE"] = True
        elif st > 0.85:
            p["in_HE"] = True
        people = [p] + ([{"age": age}] if rng.random() < 0.3 else [])
        b = dict(would_claim_uc=False, would_claim_pc=False, would_claim_council_tax_reduction=rng.random() < 0.8)
        inc = rng.choice([0, -500, 9000, 60000, rng.randint(800000, 2500000) / 100])
        b["council_tax_reduction_applicable_income"] = inc
        b["council_tax_reduction_working_age_applicable_income"] = inc
        if i:
            b["liable_for_share_of_household_rent"] = rng.random() < 0.8
        fams.append((people, b))
    return hh(country, bill, rng.choice("ABCDEFGH"), la=la), fams


def test_drawn():
    out = []
    for y in (2018, 2022, 2026):
        rng = random.Random(y)
        homes = [draw(rng) for _ in range(1500)]
        s = sim(homes, y)
        v = lambda n, t=s: np.asarray(t.calculate(n, y)).astype(float)
        got, simulates = v(CTR), v("council_tax_reduction_household_has_simulated_claim") > 0
        bill = np.array([h[0]["council_tax"] for h in homes])
        eng = np.array([h[0]["country"] == "ENGLAND" for h in homes])
        ni = np.array([h[0]["country"] == "NORTHERN_IRELAND" for h in homes])
        bad = simulates & (got > bill + 0.005)
        out.append(f"{y}: simulated {simulates.sum()}, over the bill {bad.sum()} {[homes[j] for j in np.where(bad)[0][:2]]}; no simulated claim and over {int((~simulates & (got > bill + 0.005)).sum())}; negative {(got < 0).sum()}; nan {np.isnan(got).sum()}; tiny outside England {int((~eng & simulates & (got > 0) & (got < 0.00499)).sum())}; NI above nil {int((ni & (got > 0)).sum())}")
        half = sim(homes[::3], y)
        a, b = np.asarray(half.calculate(CTR, y)), np.asarray(s.calculate(CTR, y))[::3]
        out.append(f"{y}: alone or with others differ {int((a != b).sum())}, most {abs(a - b).max():.3g}")
        turned = sim([(h, list(f)) for h, f in reversed(homes)], y)
        out.append(f"{y}: other order differs {int((np.asarray(turned.calculate(CTR, y))[::-1] != np.asarray(s.calculate(CTR, y))).sum())}")
    pytest.fail("\n".join(out))
