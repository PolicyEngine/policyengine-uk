"""Throwaway: households tried by the checker."""

import itertools

import pytest

from policyengine_uk.tests.test_owner_site_payment_liability import NATIONS, support

SITE = "has_qualifying_site_or_mooring_liability"


def fam(age, people, **facts):
    return {"ages": [age], "facts": facts, "people": [people]}


def home(families, rent=5200):
    return dict(place=NATIONS[0], tenure="OWNED_OUTRIGHT", rent=rent, head=0, families=list(enumerate(families)))


def test_lodger_supplied_as_not_liable():
    out = []
    for t, age in itertools.product((True, False), (42, 72)):
        h = home([
            fam(50, {"is_liable_for_household_rent": False, "rent_paid_as_lodger": 0}, benunit_is_rent_liable=False, benunit_rent=0),
            fam(age, {"is_liable_for_household_rent": t, "rent_paid_as_lodger": 3000}, benunit_is_rent_liable=False, benunit_rent=3000),
        ])
        out.append(f"{t} {age} {support([h])}")
    owner = {SITE: True, "benunit_rent": 5200, "would_claim_pc": False}
    for a, b in itertools.product((42, 72), repeat=2):
        h = home([fam(a, {"rent_paid_as_lodger": 0}, **owner), fam(b, {"rent_paid_as_lodger": 3000}, benunit_rent=3000, would_claim_pc=False)])
        out.append(f"owner {a} lets a room to {b}: {support([h])}")
        h = home([fam(a, {"rent_paid_as_lodger": 0}, **{SITE: True}), fam(b, {"rent_paid_as_lodger": 3000})])
        out.append(f"owner {a} lets a room to {b}, amounts out: {support([h])}")
    pytest.fail("TMP " + "\n".join(out))
