import time

import numpy as np
import pandas as pd
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

ADD = "additional_residential_property_purchased"
NON = "non_residential_property_purchased"
FLAG = "property_purchased"
SDLT = "stamp_duty_land_tax"
TAX = {"LONDON": SDLT, "NORTHERN_IRELAND": SDLT, "SCOTLAND": "land_and_buildings_transaction_tax", "WALES": "land_transaction_tax"}


def homes(*households, region="LONDON", person=None):
    n = range(len(households))
    return {
        "people": {f"p{i}": {"age": {2026: 40}, **(person or {})} for i in n},
        "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in n},
        "households": {f"h{i}": {"members": [f"p{i}"], "region": {2026: region}, "rent": {2026: 0}, **households[i]} for i in n},
    }


def attempt(f):
    try:
        out = f()
        return out
    except Exception as error:
        return f"{type(error).__name__}: {str(error)[:150]}"


def taxes(sim, years=(2025, 2026, 2027, 2028), name=SDLT):
    return {y: np.asarray(sim.calculate(name, y)).round(2).tolist() for y in years}


def data(year, **extra):
    return UKSingleYearDataset(
        person=pd.DataFrame({"person_id": [1], "person_benunit_id": [1], "person_household_id": [1], "age": [40]}),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame({"household_id": [1], "household_weight": [1.0], "region": ["LONDON"], "tenure_type": ["OWNED_OUTRIGHT"], "rent": [0.0], "council_tax": [0.0], ADD: [300_000.0]}),
        fiscal_year=year,
    )


def test_show():
    L = []

    def show(label, f):
        L.append(f"{label}: {attempt(f)}")

    A, B = {ADD: {"2026-06": 300_000}}, {ADD: {"2025": 200_000, "2026": 200_000}}
    show("reviewer A,B", lambda: taxes(Simulation(situation=homes(A, B)), (2026,)))
    show("reviewer B,A", lambda: taxes(Simulation(situation=homes(B, A)), (2026,)))
    show("corrected", lambda: taxes(Simulation(situation=homes({ADD: {"2026": 300_000}}, B))))
    for name, v in ((FLAG, True), (ADD, 300_000), (NON, 400_000)):
        show(f"zeros {name[:10]}", lambda: taxes(Simulation(situation=homes({name: {"2025": 0 * v, "2026": 0 * v, "2026-06": v}, "main_residence_value": {2026: 300_000}})), (2026,)))

    def edited():
        sim = Simulation(situation=homes({ADD: {2026: 300_000, 2027: 200_000}}))
        first = taxes(sim)
        sim.set_input(ADD, "2026-06", [400_000])
        return first, [attempt(lambda: taxes(sim, (y,))) [:60] if True else 0 for y in (2025, 2026, 2027, 2028)]

    show("edited", edited)
    for region, name in TAX.items():
        for key, v in ((ADD, 300_000), (NON, 400_000)):
            show(f"{region} {key[:5]}", lambda: taxes(Simulation(situation=homes({key: {2026: v}}, region=region)), name=name))
    for period in ("ETERNITY", "month:2026-01:12", "2026-01", "month:2026-01:3", "year:2026-01:1", "2026-01-01", "2026-12", "year:2026-04", "year:2025-06:3", "2026-01-15"):
        show(f"period {period}", lambda: taxes(Simulation(situation=homes({ADD: {period: 300_000}}))))
    show("each month", lambda: taxes(Simulation(situation=homes({ADD: {f"2026-{m:02d}": 25_000 for m in range(1, 13)}}))))
    show("no period", lambda: taxes(Simulation(situation=homes({ADD: 300_000}))))
    show("no purchase", lambda: taxes(Simulation(situation=homes({}))))
    show("june nil", lambda: taxes(Simulation(situation=homes({ADD: {"2026-06": 0}}))))
    show("net income 2025, June 2026 beside 2025-2027", lambda: Simulation(situation=homes({ADD: {"2025": 0, "2026": 0, "2026-06": 5}})).calculate("household_net_income", 2025).tolist())

    class off(Reform):
        def apply(self):
            self.neutralize_variable(ADD)

    show("neutralized June", lambda: taxes(Simulation(situation=homes(A), reform=off)))
    show("reform June", lambda: taxes(Simulation(situation=homes({ADD: {"2026-06": 1, "2025": 1, "2026": 1}}), reform={"gov.hmrc.income_tax.allowances.personal_allowance.amount": 13_000})))

    def adopted(entries, receiver_data):
        donor = Simulation(situation=homes({}))
        for p, v in entries:
            donor.set_input(ADD, p, [v])
        receiver = Simulation(dataset=UKMultiYearDataset(datasets=[data(2026)])) if receiver_data else Simulation(situation=homes({}))
        receiver.build_from_populations(donor.populations)
        return taxes(receiver)

    for r in (True, False):
        show(f"adopted June {r}", lambda: adopted([(2025, 1), (2026, 1), ("2026-06", 300_000)], r))
        show(f"adopted valid {r}", lambda: adopted([(2026, 300_000)], r))

    def in_data():
        sim = Simulation(dataset=UKMultiYearDataset(datasets=[data(2026)]))
        first = taxes(sim, (2026, 2027, 2028))
        sim.set_input(ADD, "2027-06", [200_000])
        return first, taxes(sim, (2026, 2027, 2028, 2029))

    show("data June edit", in_data)
    show("axes", lambda: taxes(Simulation(situation={**homes({ADD: {2026: 0}}), "axes": [[{"name": ADD, "min": 0, "max": 300_000, "count": 3, "period": 2026}]]})))
    first = {"lifetime_isa_withdrawals": {2026: 10_000}, "lifetime_isa_withdrawals_towards_first_home": {2026: 10_000}, "lifetime_isa_first_time_buyer": {2026: True}, "lifetime_isa_months_since_first_payment": {2026: 24}}
    home = {FLAG: {2026: True}, "main_residence_value": {2026: 300_000}, "main_residential_property_purchased_with_mortgage": {2026: True}, "main_residential_property_purchased_is_first_home": {2026: True}, "main_residential_property_purchased_is_in_uk": {2026: True}}
    for label, person in (
        ("lisa 40", first),
        ("lisa 40 nil 2027", {**first, "lifetime_isa_withdrawals": {2026: 10_000, 2027: 0}}),
        ("lisa 59 then 60", {**first, "age": {2026: 59, 2027: 60, 2028: 61}}),
        ("lisa ill from 2028", {**first, "lifetime_isa_terminally_ill": {2028: True}}),
    ):
        show(label, lambda: taxes(Simulation(situation=homes(home, person=person)), (2026, 2027, 2028, 2029), "lifetime_isa_withdrawal_charge"))

    sim = Simulation(situation=homes({ADD: {2026: 300_000}}))
    sim.calculate(ADD, 2026)
    t = time.time()
    for _ in range(2_000):
        sim.calculate(ADD, 2026)
    a = time.time() - t
    sim.calculate("rent", 2026)
    t = time.time()
    for _ in range(2_000):
        sim.calculate("rent", 2026)
    L.append(f"microseconds a read: purchase {a / 2e3 * 1e6:.0f}, rent {(time.time() - t) / 2e3 * 1e6:.0f}")
    raise AssertionError("SHOW\n" + "\n".join(L))
