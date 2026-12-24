"""Throwaway: households tried by the checker."""

import itertools
import random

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


def test_print_households():
    no = {"is_liable_for_household_rent": False}
    yes = {"is_liable_for_household_rent": True}
    idle = dict(site=False, would_claim_uc=False, would_claim_housing_benefit=False)
    out = []
    soc = {"qualifying_site_or_mooring_provider_is_social": True}
    c = fam([42, 42], benunit_rent=5400, **soc)
    s = fam([72], benunit_rent=5400, **soc)
    out.append(say("P1b couple UC + 72 HB, 5400 each", [home([c, s], 5400), home([c, s], 5400, head=1)]))
    out.append(say("P1b 3600/1800 supplied", [home([fam([42, 42], benunit_rent=3600, **soc), fam([72], benunit_rent=1800, **soc)], 5400)]))
    out.append(say("P1b 72 reports 5200, 42 reports 2600", [home([fam([72], benunit_rent=5200), fam([42], benunit_rent=2600)])]))
    for a, b in ((None, None), (False, True), (True, True), (True, False)):
        p = [None if x is None else [{"is_liable_for_household_rent": x}] for x in (a, b)]
        for age in (42, 72):
            out.append(say(f"P1c {a} {b} age {age}", [home([fam([age], p[0], benunit_rent=5200), fam([age], p[1], benunit_rent=2600)], 7800)]))
    for x, y, r in ((3466.67, 1733.34, 5200), (3466.67, 1733.33, 5200), (3466.84, 1733.16, 5200), (-100, 5200, 5200), (0, 5200, 5200), (5200, 2600, 0), (100000, 100000, 100000)):
        out.append(say(f"amounts {x} {y} rent {r}", [home([fam([42], benunit_rent=x, **soc), fam([72], benunit_rent=y, **soc)], r)]))
    out.append(say("omitted amounts couple+single", [home([c0, fam([72], **soc)], 5400) for c0 in [fam([42, 42], **soc)]]))
    out.append(say("adult child recorded liable", [home([fam([a, 25], [no, yes], is_married=False)]) for a in (42, 72)]))
    out.append(say("parent recorded, adult child not", [home([fam([a, 25], [yes, no], is_married=False)]) for a in (42, 72)]))
    out.append(say("parent and adult child both, plus other owner, amounts 5200 2600", [home([fam([a, 25], [yes, yes], is_married=False, benunit_rent=5200), fam([42], [yes], benunit_rent=2600)], 7800) for a in (42, 72)]))
    out.append(say("rented home council 6000 + site 2600", [home([fam([a], site=False, benunit_rent=6000), fam([b], benunit_rent=2600, **soc)], 8600, tenure="RENT_FROM_COUNCIL") for a, b in itertools.product((42, 72), (42, 72))]))
    out.append(say("rented home, amounts out", [home([fam([42], site=False), fam([72], **soc)], 8600, tenure="RENT_FROM_COUNCIL")]))
    out.append(say("owner beside a home that enters amounts: owner's amount left out", [home([fam([42])]), home([fam([42], site=False, benunit_rent=3000)], tenure="RENT_PRIVATELY")]))
    for a, b in itertools.product((42, 72), repeat=2):
        out.append(say(f"one bill, second also lodges, {a} {b}", [home([fam([a], [{"rent_paid_as_lodger": 0}], benunit_rent=5200, **soc), fam([b], [{"rent_paid_as_lodger": 1000}], benunit_rent=6200, **soc)])]))
        out.append(say(f"rented, one bill, second also lodges, {a} {b}", [home([fam([a], [{"rent_paid_as_lodger": 0}], benunit_rent=5200, site=False), fam([b], [{"rent_paid_as_lodger": 1000}], benunit_rent=6200, **soc)], tenure="RENT_FROM_COUNCIL")]))
    out.append(say("site amount is only the lodging", [home([fam([42], [{"rent_paid_as_lodger": 0}], benunit_rent=5200, **soc), fam([42], [{"rent_paid_as_lodger": 1000}], benunit_rent=1000, **soc)])]))
    sim = build([home([fam([42])])])
    out.append(f"worked UC {sim.calculate('universal_credit', 2026)} HB72 {build([home([fam([72])])]).calculate('housing_benefit', 2026)}")
    pytest.fail("\n".join(out))


VARIABLES = [
    "uc_eligible_rent", "uc_non_dep_deductions", "LHA_allowed_bedrooms", "uc_LHA_cap",
    "uc_housing_costs_element", "universal_credit", "housing_benefit_eligible_rent",
    "housing_benefit_non_dep_deductions", "housing_benefit", "housing_benefit_LHA_allowed_bedrooms",
    "housing_benefit_shares_accommodation", "is_lha_shared_accommodation_rate_specified_renter",
    "benunit_rent", "share_of_household_rent",
]


@pytest.mark.parametrize("supplied", SUPPLIED, ids=lambda n: "+".join(sorted(n)))
def test_one_owner_whoever_is_head(supplied):
    """Rents above the cap, young owners, children, adult children, a head's
    whole family of non-dependants, income: the same whoever is the head."""
    draw = random.Random(77)
    homes = []
    for n in range(160):
        owner_ages = draw.choice([[25], [30], [42], [72], [42, 40], [42, 8], [45, 24], [72, 70], [30, 5]])
        fams = [fam(owner_ages, is_married=len(owner_ages) == 2 and owner_ages[1] > 30,
                    qualifying_site_or_mooring_provider_is_social=draw.random() < 0.3)]
        for _ in range(draw.choice([1, 1, 2])):
            a = draw.choice([[30], [19], [72], [42, 40], [40, 9], [40, 23]])
            fams.append(fam(a, site=False, is_married=len(a) == 2 and a[1] > 30,
                            would_claim_uc=draw.random() < 0.5 and a[0] < 70))
        rent = draw.choice([5200.39, 15000, 30000.01])
        for i, f in enumerate(fams):
            f["people"] = [
                {"employment_income": draw.choice([0, 0, 9000, 25000]) if age > 18 else 0}
                for age in f["ages"]
            ]
            if "tenancy" in supplied:
                for p in f["people"]:
                    p["is_liable_for_household_rent"] = False
            if "amount" in supplied:
                f["facts"]["benunit_rent"] = rent * (i == 0)
            if "family liability" in supplied:
                f["facts"]["benunit_is_rent_liable"] = i == 0
        homes.append(home(fams, rent, place=NATIONS[n % 4]))
    first = build(homes)
    moved = build([{**h, "head": 1} for h in homes])
    bad = []
    owners = np.cumsum([0] + [len(h["families"]) for h in homes[:-1]])
    for v in VARIABLES:
        a, b = first.calculate(v, 2026), moved.calculate(v, 2026)
        if first.tax_benefit_system.variables[v].entity.key != "benunit":
            continue
        d = np.flatnonzero(~np.isclose(a[owners].astype(float), b[owners].astype(float), atol=0.01))
        if len(d):
            bad.append(f"{v}: {len(d)} differ, e.g. {homes[d[0]]} {a[owners][d[0]]} {b[owners][d[0]]}")
    if bad:
        pytest.fail("\n".join(bad))


def test_personal_amounts_equal_family_amounts():
    homes = drawn_homes(random.Random(5), 200, {"amount"})
    personal = []
    for h in homes:
        fams = []
        for f, family in h["families"]:
            facts = dict(family["facts"])
            amount = facts.pop("benunit_rent")
            n = len(family["ages"])
            fams.append((f, {**family, "facts": facts, "people": [{"personal_rent": amount / n}] * n}))
        personal.append({**h, "families": fams})
    bad = [f"{h} {a} {b}" for h, a, b in zip(homes, support(homes), support(personal)) if a != pytest.approx(b, abs=0.02)]
    if bad:
        pytest.fail(f"{len(bad)}\n" + "\n".join(bad[:4]))


@pytest.mark.parametrize("supplied", SUPPLIED, ids=lambda n: "+".join(sorted(n)))
def test_branch_clone_reform_and_order(supplied):
    homes = drawn_homes(random.Random(8), 60, supplied)
    names = ["uc_housing_costs_element", "housing_benefit", "uc_non_dep_deductions", "share_of_household_rent"]
    plain = build(homes)
    expected = [plain.calculate(v, 2026) for v in names]
    fresh = build(homes)
    branch = fresh.get_branch("try", clone_system=True)
    for v, e in zip(names, expected):
        np.testing.assert_array_equal(branch.calculate(v, 2026), e, err_msg="branch " + v)
    inner = branch.get_branch("inner")
    np.testing.assert_array_equal(inner.calculate(names[0], 2026), expected[0])
    twin = build(homes).clone()
    for v, e in zip(names[::-1], expected[::-1]):
        np.testing.assert_array_equal(twin.calculate(v, 2026), e, err_msg="clone " + v)


def skip_years():
    out = []
    path = None
    base = home([fam([30], site=False, would_claim_uc=False), fam([42])])
    pens = home([fam([30], site=False, would_claim_uc=False), fam([72])])
    sim = build([base, pens])
    params = sim.tax_benefit_system.parameters
    hits = [p.name for p in params.get_descendants() if "non_dep" in p.name and "amount" in p.name][:8]
    out.append("params " + ", ".join(hits))
    for y in (2024, 2025, 2026, 2027, 2028):
        out.append(f"{y} uc {sim.calculate('uc_housing_costs_element', y)} ded {sim.calculate('uc_non_dep_deductions', y)} hb {sim.calculate('housing_benefit', y)} hbded {sim.calculate('housing_benefit_non_dep_deductions', y)} rent {sim.calculate('rent', y)} site {sim.calculate(SITE, y)}")
    mtr = build([home([fam([30], site=False, would_claim_uc=False), fam([42], [{"employment_income": 15000}])])])
    out.append(f"mtr {mtr.calculate('marginal_tax_rate', 2026)}")
    out.append(f"net {mtr.calculate('household_net_income', 2026)}")
    pytest.fail("\n".join(out))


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
            paid = 1000 * (draw.random() < 0.3 and f != h["head"] and family["facts"][SITE])
            people = family.setdefault("people", [{} for _ in family["ages"]])
            people[0]["rent_paid_as_lodger"] = paid
            extra += paid
            if paid and "amount" in supplied:
                family["facts"]["benunit_rent"] += paid
        h["extra"] = extra
    bad = [
        f"{h} {a}"
        for h, a in zip(homes, support(homes))
        if any(f["facts"][SITE] for _, f in h["families"]) and sum(a.values()) > h["rent"] + h["extra"] + 0.02
    ]
    if bad:
        pytest.fail(f"{len(bad)} of {len(homes)} " + bad[0][-330:])



def test_reform_of_contribution():
    """A contribution of 100 a month: 5,200 - 1,200 whoever is the head."""
    path = "gov.dwp.universal_credit.elements.housing.non_dep_deduction.amount"
    for head in (0, 1):
        people = {
            "friend": {"age": {2026: 30}, "is_household_head": {2026: head == 0}, "is_liable_for_household_rent": {2026: False}},
            "owner": {"age": {2026: 42}, "is_household_head": {2026: head == 1}, "is_liable_for_household_rent": {2026: False}},
        }
        benunits = {
            "a": {"members": ["friend"], "would_claim_uc": {2026: False}},
            "b": {"members": ["owner"], "would_claim_uc": {2026: True}, SITE: {2026: True}},
        }
        households = {"h": {"members": ["friend", "owner"], "country": {2026: "ENGLAND"}, "region": {2026: "LONDON"}, "brma": {2026: "INNER_SOUTH_EAST_LONDON"}, "tenure_type": {2026: "OWNED_OUTRIGHT"}, "rent": {2026: 5200}}}
        sim = Simulation(
            situation=dict(people=people, benunits=benunits, households=households),
            scenario=Scenario(parameter_changes={path: {"2026-01-01.2026-12-31": 100}}),
        )
        got = sim.calculate("uc_housing_costs_element", 2026)
        base = sim.baseline.calculate("uc_housing_costs_element", 2026) if sim.baseline else None
        assert got[1] == pytest.approx(4000, abs=0.01), (got, base)
        assert base is None or base[1] == pytest.approx(4041.4, abs=0.01), base
