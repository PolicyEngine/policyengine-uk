"""Temporary checks, not for merging."""

import random

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_owner_site_payment_liability import (
    LONDON,
    NATIONS,
    SUPPLIED,
    build,
    drawn_homes,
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


@pytest.mark.parametrize("supplied", SUPPLIED, ids=lambda n: "+".join(sorted(n)))
@pytest.mark.parametrize("tenure", ["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"])
def test_more_facts_never_pay_more_than_the_bills(supplied, tenure):
    draw = random.Random(99)
    homes = drawn_homes(draw, 240, supplied, tenure=tenure)
    for h in homes:
        extra = 0
        for f, family in h["families"]:
            family["facts"]["liable_for_share_of_household_rent"] = draw.random() < 0.4
            facts = family["facts"]
            owes = facts[SITE] and facts.get("benunit_is_rent_liable", True) and facts.get("benunit_rent", 1) > 0
            h["owes"] = h.get("owes", False) or owes
            paid = 1000 * (draw.random() < 0.3 and f != h["head"] and owes)
            people = family.setdefault("people", [{} for _ in family["ages"]])
            people[0]["rent_paid_as_lodger"] = paid
            extra += paid
            if paid and "amount" in supplied:
                family["facts"]["benunit_rent"] += paid
        h["extra"] = extra
    bad = [
        f"{h} {a}"
        for h, a in zip(homes, support(homes))
        if h["owes"] and sum(a.values()) > h["rent"] + h["extra"] + 0.02
    ]
    if bad:
        pytest.fail(f"TMPBOUND {len(bad)} of {len(homes)} " + bad[0][-380:])


@pytest.mark.parametrize("tenure", ["RENT_PRIVATELY", "RENT_FROM_COUNCIL"])
@pytest.mark.parametrize("zeros", [False, True])
def test_owners_like_tenants(tenure, zeros):
    draw = random.Random(77)
    owners, tenants = [], []
    for n in range(320):
        size = draw.choice([1, 2, 2, 3])
        payers = [True] + [draw.random() < 0.4 for _ in range(size - 1)]
        draw.shuffle(payers)
        ages = [draw.choice([[24], [42], [72], [42, 40], [72, 70]]) if p else draw.choice([[19], [30], [72], [40, 38]]) for p in payers]
        pays = [p and not (zeros and i % 2 == n % 2) for i, p in enumerate(payers)]
        total = max(1, sum(len(a) for a, p in zip(ages, pays) if p))
        incomes = [[draw.choice([0, 0, 12000, 40000]) for _ in a] for a in ages]
        head, place = draw.randrange(size), NATIONS[n % 4]
        rent = draw.choice([3000.25, 9000, 30000])
        for site, out in ((True, owners), (False, tenants)):
            fams = []
            for a, p, q, inc in zip(ages, payers, pays, incomes):
                facts = {"benunit_rent": rent * len(a) / total * q, "would_claim_pc": False, "liable_for_share_of_household_rent": False}
                facts[SOCIAL] = site and tenure == "RENT_FROM_COUNCIL"
                if not p:
                    facts |= dict(would_claim_uc=False, would_claim_housing_benefit=False)
                fams.append(fam(a, [{"is_liable_for_household_rent": p, "employment_income": 0 if p else i} for i in inc], site=p and site, **facts))
            out.append(home(fams, rent, head, place, "OWNED_OUTRIGHT" if site else tenure))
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


def test_probe():
    out, s = [], {SOCIAL: True}
    friend = fam([30], site=False, benunit_rent=0, would_claim_uc=False, would_claim_housing_benefit=False)
    for a, b in ((42, 42), (72, 72), (42, 72)):
        for amounts in ((5200, 0), (0, 5200)):
            two = [fam([a], benunit_rent=amounts[0], would_claim_pc=False, **s), fam([b], benunit_rent=amounts[1], would_claim_pc=False, **s)]
            for h in (0, 1):
                out.append(say(f"{a}/{b} pay {amounts} head {h}", home(two, head=h)) + say(" with friend", home(two + [friend], head=h)))
    out.append(say("other home enters amounts", home([fam([42]), fam([72])]), home([fam([42], site=False, benunit_rent=3000)], 3000, tenure="RENT_PRIVATELY")))
    pytest.fail("TMP2 " + "\n".join(out))


