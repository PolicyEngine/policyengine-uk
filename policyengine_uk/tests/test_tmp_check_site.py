"""Throwaway: households tried by the checker."""

import itertools
import random

import numpy as np
import pytest

from policyengine_uk.tests.test_owner_site_payment_liability import (
    NATIONS,
    SUPPLIED,
    build,
    drawn_homes,
    support,
)

SITE = "has_qualifying_site_or_mooring_liability"


def fam(ages, people=None, site=True, **facts):
    f = {"ages": ages, "facts": {SITE: site, **facts}}
    if people:
        f["people"] = people
    return f


def home(families, rent=5200, head=0, place=NATIONS[0], tenure="OWNED_OUTRIGHT"):
    return dict(place=place, tenure=tenure, rent=rent, head=head, families=list(enumerate(families)))


def say(title, homes):
    return f"{title}: " + " | ".join("/".join(f"{v:.2f}" for v in h.values()) for h in support(homes))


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


def test_owners_like_council_tenants():
    """Owners of a social provider's site against council tenants with the same
    recorded liability: the same deductions and the same support."""
    draw = random.Random(31)
    owners, tenants = [], []
    for n in range(240):
        size = draw.choice([2, 2, 3])
        payers = [True] + [draw.random() < 0.4 for _ in range(size - 1)]
        draw.shuffle(payers)
        ages = [draw.choice([[42], [72], [42, 40], [72, 70]]) if p else draw.choice([[30], [72], [40, 38]]) for p in payers]
        total = sum(len(a) for a, p in zip(ages, payers) if p)
        incomes = [[draw.choice([0, 0, 12000, 40000]) for _ in a] for a in ages]
        head, place = draw.randrange(size), NATIONS[n % 4]
        for kind, out in (("own", owners), ("rent", tenants)):
            fams = []
            for a, p, inc in zip(ages, payers, incomes):
                facts = {"benunit_rent": 6000 * len(a) / total * p, "would_claim_pc": False,
                         "liable_for_share_of_household_rent": False}
                if not p:
                    facts |= dict(would_claim_uc=False, would_claim_housing_benefit=False)
                if kind == "own":
                    facts["qualifying_site_or_mooring_provider_is_social"] = True
                fams.append(fam(a, [{"is_liable_for_household_rent": p, "employment_income": 0 if p else i} for i in inc],
                                site=p and kind == "own", **facts))
            out.append(home(fams, 6000, head, place, "OWNED_OUTRIGHT" if kind == "own" else "RENT_FROM_COUNCIL"))
    a, b = build(owners), build(tenants)
    flat = [(h, f) for h, x in enumerate(owners) for f, _ in x["families"]]
    out = []
    for v in ("uc_non_dep_deductions", "housing_benefit_non_dep_deductions", "uc_eligible_rent", "housing_benefit_eligible_rent", "housing_benefit", "uc_housing_costs_element"):
        x, y = a.calculate(v, 2026), b.calculate(v, 2026)
        mask = np.array([owners[h]["families"][f][1]["facts"][SITE] for h, f in flat])
        d = np.flatnonzero(mask & ~np.isclose(x, y, atol=0.02))
        if len(d):
            h, f = flat[d[0]]
            slim = [(m["ages"], m["facts"][SITE], [p["employment_income"] for p in m["people"]]) for _, m in owners[h]["families"]]
            out.append(f"{v}: {len(d)}; head {owners[h]['head']} family {f} {slim} owner {x[d[0]]} tenant {y[d[0]]}")
    if out:
        pytest.fail("TMPSAME " + "\n".join(out))


def test_print():
    yes, no = {"is_liable_for_household_rent": True}, {"is_liable_for_household_rent": False}
    out = []
    for tenure in ("OWNED_OUTRIGHT", "RENT_FROM_COUNCIL"):
        for a, b in ((42, 25), (45, 24), (50, 25), (72, 25), (72, 45)):
            h = home([fam([a, b], is_married=False, site=tenure[0] == "O", qualifying_site_or_mooring_provider_is_social=True)], tenure=tenure)
            sim = build([h])
            out.append(say(f"{tenure} {a} {b}", [h]) + f" {sim.calculate('is_claimant_or_partner', 2026)}")
    for t, age in itertools.product((yes, no), (42, 72)):
        h = home([fam([50], [no | {"rent_paid_as_lodger": 0}], site=False, benunit_is_rent_liable=False, benunit_rent=0),
                  fam([age], [t | {"rent_paid_as_lodger": 1000}], site=False, benunit_is_rent_liable=False, benunit_rent=1000)])
        out.append(say(f"lodger supplied False, tenancy {t} {age}", [h]))
    h = home([fam([42], [yes], benunit_is_rent_liable=False, benunit_rent=5200)])
    out.append(say("owner supplied False with tenancy", [h]))
    out.append(say("owner beside a home that enters amounts", [home([fam([42])]), home([fam([42], site=False, benunit_rent=3000)], tenure="RENT_PRIVATELY")]))
    pytest.fail("TMPPRINT " + "\n".join(out))
