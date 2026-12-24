"""Throwaway: edge cases of site payments."""

import random

import numpy as np
import pytest

from policyengine_uk.tests.test_owner_site_payment_liability import (
    LONDON,
    SUPPLIED,
    build,
    drawn_homes,
)

SITE = "has_qualifying_site_or_mooring_liability"


def home(families, head=0, rent=5_200, tenure="OWNED_OUTRIGHT"):
    return dict(place=LONDON, tenure=tenure, rent=rent, head=head, families=families)


def family(age, people=None, **facts):
    f = {"ages": [age], "facts": facts}
    if people:
        f["people"] = [people]
    return f


NAMES = """share_of_household_rent benunit_rent uc_housing_costs_element universal_credit
uc_non_dep_deductions housing_benefit housing_benefit_non_dep_deductions
council_tax_reduction pension_credit""".split()


def show(homes, year=2026):
    sim = build(homes)
    return "; ".join(
        f"{n[:14]}={[round(float(x), 2) for x in sim.calculate(n, year)]}"
        for n in NAMES
    )


def test_pension_credit_head():
    out = []
    for owner in (42, 72):
        for head in (0, 1):
            fs = [
                (0, family(72, would_claim_pc=True)),
                (1, family(owner, would_claim_pc=False, **{SITE: True})),
            ]
            out.append(f"owner{owner} head{head}: " + show([home(fs, head)]))
    pytest.fail(" || ".join(out[:2]), pytrace=False)


def test_pension_credit_head_hb():
    out = []
    for head in (0, 1):
        fs = [
            (0, family(72, would_claim_pc=True)),
            (1, family(72, would_claim_pc=False, **{SITE: True})),
        ]
        out.append(f"head{head}: " + show([home(fs, head)]))
    pytest.fail(" || ".join(out), pytrace=False)


@pytest.mark.parametrize("age", [42, 72])
def test_friend_declared(age):
    out = []
    for facts in (
        dict(benunit_is_rent_liable=True),
        dict(benunit_rent=5_200),
        dict(benunit_rent=1),
    ):
        mine = {k: (5_200 if k == "benunit_rent" else True) for k in facts}
        fs = [
            (0, family(30, would_claim_uc=False, **facts)),
            (1, family(age, **{SITE: True}, **mine)),
        ]
        sim = build([home(fs, 0)])
        out.append(
            f"{facts}: "
            + str(
                [
                    round(float(x), 2)
                    for n in ("uc_housing_costs_element", "housing_benefit")
                    for x in sim.calculate(n, 2026)
                ]
            )
        )
    pytest.fail(" || ".join(out), pytrace=False)


def test_later_year():
    fs = [
        (0, family(42, benunit_rent=5_200, **{SITE: True})),
        (1, family(42, benunit_rent=2_600, **{SITE: True})),
    ]
    pytest.fail(show([home(fs, 0, 7_800)], 2027), pytrace=False)


@pytest.mark.parametrize("age", [42, 72])
def test_ctr(age):
    out = []
    for head in (0, 1):
        for site in (False, True):
            fs = [(0, family(30, would_claim_uc=False)), (1, family(age, **{SITE: site}))]
            h = home(fs, head)
            h["place"] = {**LONDON, "council_tax": 1_500}
            sim = build([h])
            out.append(
                (
                    head,
                    site,
                    [round(float(x), 2) for x in sim.calculate("council_tax_reduction", 2026)],
                )
            )
    pytest.fail(str(out), pytrace=False)


@pytest.mark.parametrize("age", [42, 72])
def test_owner_also_lodges(age):
    out = []
    for rent in (5_200, 6_200, None):
        facts = {} if rent is None else {"benunit_rent": rent}
        other = {} if rent is None else {"benunit_rent": 0}
        fs = [
            (0, family(30, would_claim_uc=False, **other)),
            (1, family(age, {"rent_paid_as_lodger": 1_000}, **{SITE: True}, **facts)),
        ]
        fs[0][1]["people"] = [{"rent_paid_as_lodger": 0}]
        sim = build([home(fs, 0)])
        out.append(
            (
                rent,
                [
                    round(float(x), 2)
                    for n in ("uc_eligible_rent", "uc_housing_costs_element", "housing_benefit_eligible_rent", "housing_benefit")
                    for x in sim.calculate(n, 2026)
                ],
            )
        )
    pytest.fail(str(out), pytrace=False)


ORDERED = """share_of_household_rent personal_rent benunit_rent benunit_is_rent_liable
uc_eligible_rent uc_housing_costs_element universal_credit housing_benefit_eligible_rent
housing_benefit council_tax_reduction pension_credit household_net_income""".split()


@pytest.mark.parametrize("supplied", SUPPLIED, ids=lambda n: "+".join(sorted(n)))
def test_order_of_calculation(supplied):
    homes = drawn_homes(random.Random(7), 60, supplied)
    first, last = build(homes), build(homes)
    a = {v: first.calculate(v, 2026) for v in ORDERED}
    b = {v: last.calculate(v, 2026) for v in reversed(ORDERED)}
    for v in ORDERED:
        np.testing.assert_array_equal(a[v], b[v], err_msg=v)
