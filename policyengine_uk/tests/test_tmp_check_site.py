"""Temporary checks, not for merging."""

import random

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_owner_site_payment_liability import (
    LONDON,
    NATIONS,
    build,
    support,
)

SITE = "has_qualifying_site_or_mooring_liability"
SOCIAL = "qualifying_site_or_mooring_provider_is_social"


def fam(ages, people=None, site=True, **facts):
    f = {"ages": ages, "facts": {SITE: site, **facts}}
    if people:
        f["people"] = people
    return f


def home(families, rent=5200, head=0, place=LONDON, tenure="OWNED_OUTRIGHT"):
    return dict(place=place, tenure=tenure, rent=rent, head=head, families=list(enumerate(families)))


def say(title, *homes):
    return f"{title}: " + " | ".join("/".join(f"{v:.2f}" for v in h.values()) for h in support(list(homes)))


def test_reviewer():
    out, no = [], {"is_liable_for_household_rent": False}
    for age in (42, 72):
        for friends in (1, 2):
            for head in (0, friends):
                fams = [fam([30], [no], site=False, benunit_rent=0, would_claim_uc=False, would_claim_housing_benefit=False) for _ in range(friends)]
                out.append(say(f"P1a owner {age} friends {friends} head {head}", home(fams + [fam([age], [no], benunit_rent=5200)], head=head)))
    s = {SOCIAL: True}
    out.append(say("P1b couple 42, single 72", home([fam([42, 42], benunit_rent=5400, **s), fam([72], benunit_rent=5400, **s)], 5400)))
    out.append(say("P1b 72/5200 42/2600", home([fam([72], benunit_rent=5200, **s), fam([42], benunit_rent=2600, **s)])))
    for a in (None, False, True):
        for b in (None, False, True):
            if (a is None) != (b is None):
                continue
            p = [None if t is None else [{"is_liable_for_household_rent": t}] for t in (a, b)]
            for age in (42, 72):
                out.append(say(f"P1c {a}/{b} {age}", home([fam([age], p[0], benunit_rent=5200, **s), fam([age], p[1], benunit_rent=2600, **s)], 7800)))
    pytest.fail("TMP1 " + "\n".join(out))


def test_probe():
    out, s = [], {SOCIAL: True}
    out.append(say("personal_rent only", home([fam([42], [{"personal_rent": 5200}], **s), fam([72], [{"personal_rent": 2600}], **s)], 7800)))
    out.append(say("personal_rent only, one bill twice", home([fam([42], [{"personal_rent": 5200}], **s), fam([72], [{"personal_rent": 5200}], **s)], 5200)))
    out.append(say("thirds rounded, sum equal", home([fam([42], benunit_rent=3466.67, **s), fam([72], benunit_rent=1733.33, **s)])))
    out.append(say("a penny over", home([fam([42], benunit_rent=3466.67, **s), fam([72], benunit_rent=1733.34, **s)])))
    out.append(say("large pence", home([fam([42], benunit_rent=33333.37, **s), fam([72], benunit_rent=66666.71, **s)], 100000.08)))
    out.append(say("negative", home([fam([42], benunit_rent=-100, **s), fam([72], benunit_rent=5200, **s)])))
    out.append(say("own amount above the rent", home([fam([42], benunit_rent=5200, **s)], 3000)))
    out.append(say("nothing entered", home([fam([42], **s), fam([72], **s)], 0)))
    out.append(say("mixed-age couple 72/42", home([fam([72, 42], would_claim_uc=True, would_claim_housing_benefit=False, benunit_rent=5200, **s), fam([72], benunit_rent=5200, **s)])))
    for place in NATIONS:
        out.append(say(f"{place['region']} left out, couple 42 + single 72 + friend head", home([fam([30], site=False, would_claim_uc=False), fam([42, 40], **s), fam([72], **s)], 5400, place=place)))
    sim = build([home([fam([42])]), home([fam([72])]), home([fam([42], site=False)])])
    out.append(f"body: uc {sim.calculate('universal_credit', 2026)} hb {sim.calculate('housing_benefit', 2026)}")
    pytest.fail("TMP2 " + "\n".join(out))


def test_owners_like_private_tenants():
    draw = random.Random(77)
    owners, tenants = [], []
    for n in range(320):
        size = draw.choice([1, 2, 2, 3])
        payers = [True] + [draw.random() < 0.4 for _ in range(size - 1)]
        draw.shuffle(payers)
        ages = [draw.choice([[24], [42], [72], [42, 40], [72, 70]]) if p else draw.choice([[19], [30], [72], [40, 38]]) for p in payers]
        total = sum(len(a) for a, p in zip(ages, payers) if p)
        incomes = [[draw.choice([0, 0, 12000, 40000]) for _ in a] for a in ages]
        head, place = draw.randrange(size), NATIONS[n % 4]
        rent = draw.choice([3000.25, 9000, 30000])
        for site, out in ((True, owners), (False, tenants)):
            fams = []
            for a, p, inc in zip(ages, payers, incomes):
                facts = {"benunit_rent": rent * len(a) / total * p, "would_claim_pc": False, "liable_for_share_of_household_rent": False}
                if not p:
                    facts |= dict(would_claim_uc=False, would_claim_housing_benefit=False)
                fams.append(fam(a, [{"is_liable_for_household_rent": p, "employment_income": 0 if p else i} for i in inc], site=p and site, **facts))
            out.append(home(fams, rent, head, place, "OWNED_OUTRIGHT" if site else "RENT_PRIVATELY"))
    a, b = build(owners), build(tenants)
    flat = [(h, f) for h, x in enumerate(owners) for f, _ in x["families"]]
    mask = np.array([owners[h]["families"][f][1]["facts"][SITE] for h, f in flat])
    out = []
    for v in ("LHA_allowed_bedrooms", "uc_LHA_cap", "uc_non_dep_deductions", "uc_eligible_rent", "uc_housing_costs_element", "universal_credit", "housing_benefit_non_dep_deductions", "housing_benefit_eligible_rent", "housing_benefit"):
        x, y = a.calculate(v, 2026), b.calculate(v, 2026)
        d = np.flatnonzero(mask & ~np.isclose(x, y, atol=0.02))
        out.append(f"{v}: {len(d)} of {mask.sum()} differ, sum {x[mask].sum():.2f}")
        for i in d[:2]:
            h, f = flat[i]
            slim = [(m["ages"], m["facts"][SITE], m["facts"]["benunit_rent"], [p["employment_income"] for p in m["people"]]) for _, m in owners[h]["families"]]
            out.append(f"   {owners[h]['place']['region']} head {owners[h]['head']} family {f} {slim} owner {x[i]} tenant {y[i]}")
    pytest.fail("TMP3 " + "\n".join(out))


def test_reform_and_years():
    out = []
    ages = {"friend": 30, "owner": 42}
    for year in (2025, 2027, 2029):
        for age in (42, 72):
            situation = dict(
                people={n: {"age": {year: a if n == "friend" else age}, "state_pension": {year: 0}, "is_household_head": {year: n == "friend"}} for n, a in ages.items()},
                benunits={
                    n: {"members": [n], "would_claim_uc": {year: n == "owner" and age < 70}, "would_claim_housing_benefit": {year: n == "owner" and age >= 70}, SITE: {year: n == "owner"}}
                    for n in ages
                },
                households={"h": {"members": list(ages), "tenure_type": {year: "OWNED_OUTRIGHT"}, "accommodation_type": {year: "MOBILE"}, "rent": {year: 5200}, **{k: {year: v} for k, v in LONDON.items()}}},
            )
            for reform in (None, {"gov.dwp.universal_credit.elements.housing.non_dep_deduction.amount": {f"{year}-01-01.2100-12-31": 0}}):
                try:
                    sim = Simulation(situation=situation, reform=reform)
                    vals = [sim.calculate(v, year).round(2).tolist() for v in ("uc_housing_costs_element", "uc_non_dep_deductions", "housing_benefit", "housing_benefit_non_dep_deductions")]
                except Exception as e:
                    vals = repr(e)[:200]
                out.append(f"{year} {age} reform {bool(reform)}: {vals}")
    pytest.fail("TMP4 " + "\n".join(out))
