"""A throwaway look at a few households. Each test fails with its figures."""

import numpy as np

from policyengine_uk import Simulation
from policyengine_uk.model_api import *
from policyengine_uk.tests.test_property_purchase_taxed_once import (
    ADDITIONAL as A,
    MAIN_PRICE,
    NON_RESIDENTIAL,
    situation,
)

Y = (2026, 2027, 2028, 2029)


def two(first, second):
    def home(i, h):
        return {"members": [f"p{i}"], "region": {2026: "LONDON"}, "rent": {2026: 0}, **h}

    return {
        "people": {"p0": {"age": {2026: 40}}, "p1": {"age": {2026: 40}}},
        "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
        "households": {"h0": home(0, first), "h1": home(1, second)},
    }


def tax(sim, years=Y):
    return {y: [round(float(x), 2) for x in sim.calculate("stamp_duty_land_tax", y)] for y in years}


def out(x):
    raise AssertionError(str(x).replace("\n", " "))


def attempt(f):
    try:
        return f()
    except Exception as e:
        return f"{type(e).__name__}: {e}"


def test_a_other_household_in_the_middle():
    out(tax(Simulation(situation=two({A: {"year:2026:3": 300_000}}, {A: {2027: 200_000}}))))


def test_b_two_households_two_years():
    out(tax(Simulation(situation=two({A: {2026: 300_000}}, {A: {2027: 200_000}}))))


def test_c_messages():
    out([attempt(lambda: tax(Simulation(situation=situation(**{A: {p: v}})))) for p, v in [("2027-02", 300_000), ("2026-06", 0), ("2026-06", 300_000)]])


def test_d_periods():
    out([attempt(lambda: tax(Simulation(situation=situation(**{A: {p: 300_000}})))) for p in ["month:2026-01:3", "month:2026-01:12", "2026-01-01", "month:2026-01:18"]])


def test_e_month_reads():
    sim = Simulation(situation=situation(**{A: {2026: 300_000}}))
    out([attempt(lambda: float(sim.calculate(v, p)[0])) for v, p in [(A, "2026-06"), (A, "2027-06"), ("stamp_duty_land_tax", "2026-06"), ("stamp_duty_land_tax", "2027-06"), (A, "year:2026-04"), (A, "year:2027-04"), (A, "year:2026:2")]])


def test_f_branch_input():
    sim = Simulation(situation=situation(**{A: {"year:2026:3": 300_000}}))
    tax(sim)
    branch = sim.get_branch("other")
    branch.set_input(A, 2027, [200_000])
    out((tax(branch), tax(sim), tax(branch.clone())))


def test_g_neutralized():
    class reform(Reform):
        def apply(self):
            self.neutralize_variable(A)

    sim = Simulation(situation=situation(**{A: {"year:2026:3": 300_000}}), reform=reform)
    out((tax(sim), tax(sim.baseline)))


def test_h_axes():
    s = situation(**{A: {2026: 300_000}})
    s["axes"] = [[{"name": A, "min": 0, "max": 300_000, "count": 3, "period": 2026}]]
    out(tax(Simulation(situation=s)))


def test_i_main_price_june():
    out(attempt(lambda: tax(Simulation(situation=situation(**{MAIN_PRICE: {"2026-06": 300_000}})))))


def test_j_order():
    sim = Simulation(situation=situation())
    x = tax(sim)
    sim.set_input(A, "year:2026:3", [300_000])
    y = tax(sim)
    sim.set_input(A, 2027, [0])
    z = tax(sim)
    sim.set_input(A, "year:2027:2", [200_000])
    out((x, y, z, tax(sim), tax(sim, Y[::-1])))


def test_k_nations():
    r = {}
    for region in ["SCOTLAND", "WALES", "NORTHERN_IRELAND"]:
        s = situation(**{A: {"year:2026:3": 300_000, 2027: 200_000}, NON_RESIDENTIAL: {2027: 400_000}})
        s["households"]["home"]["region"] = {2026: region}
        sim = Simulation(situation=s)
        r[region] = {y: [round(float(sim.calculate(v, y)[0])) for v in ("stamp_duty_land_tax", "land_and_buildings_transaction_tax", "land_transaction_tax")] for y in Y}
    out(r)


def test_l_lifetime_isa():
    s = situation(property_purchased={2026: True}, main_residence_value={2026: 300_000})
    s["people"]["adult"]["lifetime_isa_withdrawals"] = {2026: 10_000}
    sim = Simulation(situation=s)
    out({y: [float(sim.calculate(v, y)[0]) for v in ("lifetime_isa_withdrawal_charge", "lifetime_isa_withdrawals")] for y in Y} if "lifetime_isa_withdrawal_charge" in sim.tax_benefit_system.variables else [v for v in sim.tax_benefit_system.variables if "lifetime_isa" in v])


def test_m_no_year():
    out(tax(Simulation(situation=situation(**{A: 300_000})), (2025, 2026, 2027)))


def test_n_abolished():
    sim = Simulation(situation=situation(**{A: {"year:2026:3": 300_000}}))
    out(attempt(lambda: [float(sim.calculate(A, y)[0]) for y in Y]))
