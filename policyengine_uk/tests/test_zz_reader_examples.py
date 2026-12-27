import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_housing_benefit_reported_capital_properties import ni_tenant, parents_and_son
from policyengine_uk.tests.test_zz_reader_h5 import COMPLETE, NAME, build, draw, money_of, rule

Y = 2026


def show(label, make, year=Y):
    r = []
    for old in (True, False):
        s = make()
        with rule(s, old):
            r.append([np.round(s.calculate(v, year), 2).tolist() for v in (NAME, "housing_benefit")])
    return f"{label}: main cap {r[0][0]} hb {r[0][1]} | now cap {r[1][0]} hb {r[1][1]}"


def ps(savings, own, pension=9500, extra=None, complete=None, **son):
    def make():
        s = parents_and_son(savings, own, pension=pension, **son)
        for k, v in (extra or {}).items():
            s.set_input(k, Y, [v])
        if complete:
            s.set_input(COMPLETE, Y, complete)
        return s
    return make


def one(year=Y, reform=None, **home):
    fam = {"members": ["a"], "would_claim_pc": {Y: False}, "benunit_reported_capital": {Y: home.pop("entry")}}
    sit = {
        "people": {"a": {"age": {Y: 80}, "private_pension_income": {Y: 11000}}},
        "benunits": {"b": fam},
        "households": {"h": {"members": ["a"], "tenure_type": {Y: "RENT_FROM_COUNCIL"}, "rent": {Y: 7200}, **{k: {Y: v} for k, v in home.items()}}},
    }
    return lambda: Simulation(situation=sit, reform=reform) if reform else Simulation(situation=sit)


def child_case(entries):
    def make():
        return Simulation(situation={
            "people": {"t": {"age": {Y: 40}, "housing_benefit_reported": {Y: 1}}, "c": {"age": {Y: 7}}, "o": {"age": {Y: 40}}},
            "benunits": {
                "t": {"members": ["t", "c"], "would_claim_uc": {Y: False}, "benunit_reported_capital": {Y: entries[0]}},
                "o": {"members": ["o"], "would_claim_uc": {Y: False}, "benunit_reported_capital": {Y: entries[1]}}},
            "households": {"h": {"members": ["t", "c", "o"], "tenure_type": {Y: "RENT_FROM_COUNCIL"}, "rent": {Y: 6000}, "savings": {Y: 16500}}}})
    return make


def test_examples():
    L = [
        show("A 20k both", ps(20000, {"parents": 20000, "son": 0}, 9000)),
        show("A 6k/24k both", ps(30000, {"parents": 6000, "son": 24000})),
        show("A 6k/24k son only", ps(30000, {"son": 24000})),
        show("A 20k son 0 only", ps(20000, {"son": 0}, 9000)),
    ]
    for s in (25000, 16000, 16000.01):
        L.append(show(f"LISA son only {s}", ps(s, {"son": 9000}, lifetime_isa_balance=12000)))
    L += [
        show("LAND son 0", ps(10500, {"son": 0}, extra={"owned_land": 10000})),
        show("LAND both", ps(10500, {"parents": 10500, "son": 0}, extra={"owned_land": 10000})),
        show("LAND complete", ps(10500, {"son": 0}, extra={"owned_land": 10000}, complete=[10500, -1])),
        show("LAND both 20k", ps(20000, {"parents": 20000, "son": 0}, 9000, extra={"owned_land": 1})),
        show("FREE-SALE son", ps(16500, {"son": 10000}, extra={"directly_held_shares": 10000})),
        show("TERMINAL son", ps(25000, {"son": 40000}, lifetime_isa_balance=40000)),
        show("NI tenant 2018", ni_tenant, 2018),
        show("CHILD none", child_case([-1, -1])),
        show("CHILD other 0", child_case([-1, 0])),
        show("CHILD tenant 14500", child_case([14500, 0])),
        show("ONE fam entry 5000, savings 5000, land 20000", one(entry=5000, savings=5000, owned_land=20000)),
        show("ONE fam entry 17000 of savings 20000 (3000 disregarded)+resi 100k debt 200k", one(entry=5000, savings=20000, other_residential_property_value=100000, other_residential_property_secured_debt=200000)),
        show("ONE fam entry 5000 savings 20000, no prop", one(entry=5000, savings=20000)),
        show("ONE same savings+entry 15900, year 2026", one(entry=15900, savings=15900)),
        show("ONE same savings+entry 15900, year 2027", one(entry=15900, savings=15900), 2027),
        show("ONE same savings+entry 15900, year 2025", one(entry=15900, savings=15900), 2025),
        show("REFORM limit 30k, entry 20000", one(entry=20000, savings=20000, reform={"gov.dwp.housing_benefit.means_test.capital.pension_age.limit": {"2026-01-01.2026-12-31": 30000}})),
        show("REFORM land not counted, entry 5000", one(entry=5000, savings=20000, owned_land=20000, reform={"gov.dwp.housing_benefit.means_test.capital.sources": {"2026-01-01.2026-12-31": ["savings", "cash_isa"]}})),
        show("REFORM savings not counted, entry 20000", one(entry=20000, savings=20000, reform={"gov.dwp.housing_benefit.means_test.capital.sources": {"2026-01-01.2026-12-31": ["owned_land"]}})),
    ]
    pytest.fail("\n".join(L))


@pytest.mark.parametrize("year", [2024, 2026])
def test_every_variable(year):
    homes = draw(year, 24, seed=7)
    e = [money_of(f, year)[0] for h in homes for f in h["fams"]]
    a, b = build(homes, year, e), build(homes, year, e)
    names = sorted(a.tax_benefit_system.variables)
    old, moved, bad = {}, [], 0
    with rule(a, True):
        for n in names:
            try:
                old[n] = np.asarray(a.calculate(n, year))
            except Exception:
                bad += 1
    for n in old:
        try:
            x = np.asarray(b.calculate(n, year))
        except Exception:
            continue
        if x.dtype.kind in "fiub":
            d = np.abs(x.astype(float) - old[n].astype(float)) > 0.02 if x.shape == old[n].shape else np.ones(1)
        else:
            d = x != old[n]
        if d.sum():
            moved.append(f"{n}={int(d.sum())}")
    s = ", ".join(moved)
    pytest.fail(f"{year}: {len(old)} read, {bad} not readable, {len(moved)} moved\n" + "\n".join(s[i:i + 350] for i in range(0, len(s), 350)))
