"""Throwaway comparison table; fails on purpose."""
import pytest

OUT = ["housing_benefit_entitlement", "uc_housing_costs_element", "universal_credit"]


def go(people, bens, y=2026, **home):
    from policyengine_uk import CountryTaxBenefitSystem, Simulation

    v = CountryTaxBenefitSystem().variables
    h = dict(tenure_type="RENT_FROM_COUNCIL", rent=9600, num_bedrooms=2)
    h.update(home)
    s = dict(
        people={k: {a: {y: b} for a, b in p.items()} for k, p in people.items()},
        benunits={k: {a: (b if a == "members" else {y: b}) for a, b in p.items() if a == "members" or a in v} for k, p in bens.items()},
        households={"h": dict(members=list(people), **{a: {y: b} for a, b in h.items()})},
    )
    sim = Simulation(situation=s)
    return [[round(float(x), 2) for x in sim.calculate(o, y)] for o in OUT]


T = dict(age=45, is_household_head=True, is_claimant_or_partner=True)
A = dict(age=35, is_household_head=False, is_claimant_or_partner=True)


def two(field=None, amount=3000, person=True, extra=None, son=A):
    people = {"t": dict(T), "o": dict(son)}
    bens = {"a": dict(members=["t"]), "b": dict(members=["o"])}
    if field:
        if person:
            people["t"][field] = 0
            people["o"][field] = amount
        else:
            bens["a"][field] = 0
            bens["b"][field] = amount
    for k, val in (extra or {}).items():
        bens["a"][k] = val
        bens["b"][k] = 0
    return people, bens


def test_table():
    rows = []

    def add(name, *a, **k):
        try:
            rows.append(f"{name}: {go(*a, **k)}")
        except Exception as e:  # noqa: BLE001
            rows.append(f"{name}: ERR {type(e).__name__} {str(e)[:120]}")

    for r in (2, 3, 4):
        add(f"plain adult {r}", *two(), num_bedrooms=r)
        add(f"lodger 3000 {r}", *two("rent_paid_as_lodger"), num_bedrooms=r)
        add(f"boarder 3000 {r}", *two("rent_paid_as_boarder"), num_bedrooms=r)
        add(f"personal_rent 3000 {r}", *two("personal_rent"), num_bedrooms=r)
        add(f"benunit_rent 3000 {r}", *two("benunit_rent", person=False), num_bedrooms=r)
    add("single personal_rent 9600 2", {"t": dict(T, personal_rent=9600)}, {"a": dict(members=["t"])})
    add("single benunit_rent 9600 2", {"t": dict(T)}, {"a": dict(members=["t"], benunit_rent=9600)})
    p, b = two("personal_rent", 4800)
    p["t"]["personal_rent"] = 4800
    b["a"]["housing_benefit_protected_social_rent"] = 6000
    b["b"]["housing_benefit_protected_social_rent"] = 0
    add("separate rents 4800 each, first protected 6000", p, b, num_bedrooms=3)
    for reg in ("NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"):
        for y in (2019, 2026):
            add(f"protected 12000 on 9600, 1 room {reg} {y}", {"t": dict(T)}, {"a": dict(members=["t"], housing_benefit_protected_social_rent=12000)}, y=y, region=reg, num_bedrooms=1)
    for nb in (-1, 0, 1, 2, 99):
        add(f"rooms {nb}", {"t": dict(T)}, {"a": dict(members=["t"])}, num_bedrooms=nb)
    for reg in ("NORTH_EAST", "NORTHERN_IRELAND"):
        add(f"two joint tenants 3 rooms {reg}", *two(None, extra=None), num_bedrooms=3, region=reg)
    for age in (66, 67, 68):
        add(f"single aged {age} 2026", {"t": dict(T, age=age)}, {"a": dict(members=["t"])})
    for age in (60, 64, 65, 66):
        add(f"single aged {age} 2019", {"t": dict(T, age=age)}, {"a": dict(members=["t"])}, y=2019)
    pytest.fail("\n".join(rows), pytrace=False)
