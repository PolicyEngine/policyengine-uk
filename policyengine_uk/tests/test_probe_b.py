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
