"""Throwaway: households tried by the checker."""

import itertools
import random
import re

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation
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
    return dict(
        place=place, tenure=tenure, rent=rent, head=head, families=list(enumerate(families))
    )


def say(title, homes):
    return f"{title}: " + " | ".join(
        "/".join(f"{v:.2f}" for v in h.values()) for h in support(homes)
    )


@pytest.mark.parametrize("supplied", SUPPLIED, ids=lambda n: "+".join(sorted(n)))
@pytest.mark.parametrize("tenure", ["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"])
def test_more_facts_never_pay_more_than_the_bills(supplied, tenure):
    """With lodgers, sharer flags and more than two people: support stays
    within the bills, lodging included."""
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
        pytest.fail(f"{len(bad)} of {len(homes)}\n" + "\n".join(bad[:2]))


def test_print_adult_child():
    out = []
    for tenure in ("OWNED_OUTRIGHT", "RENT_FROM_COUNCIL"):
        for a, b in ((42, 25), (45, 24), (50, 25), (72, 25), (72, 45)):
            h = home([fam([a, b], is_married=False, site=tenure[0] == "O", qualifying_site_or_mooring_provider_is_social=True)], tenure=tenure)
            sim = build([h])
            out.append(say(f"{tenure} {a} {b}", [h]) + f" {sim.calculate('is_claimant_or_partner', 2026)}")
    pytest.fail("\n".join(out))
