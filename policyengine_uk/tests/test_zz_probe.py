"""Throwaway: prints made-up households."""
import json
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.model_api import Reform, Variable

SHOW = ["income_tax", "gift_aid_charge", "uses_property_allowance", "makes_marriage_allowance_election", "legacy_means_test_deducted_income_tax",
        "uc_income_tax_on_trade", "pension_credit", "savings_credit", "universal_credit", "housing_benefit", "council_tax_benefit",
        "cost_of_living_means_tested_payment", "household_net_income"]


def show(name, people, year=2026, region="LONDON", bu=None, home=None, reform=None, first=None):
    n = [f"p{i}" for i in range(len(people))]
    y = lambda d: {k: {year: v} for k, v in d.items()}
    sim = Simulation(situation=dict(
        people={a: y(p) for a, p in zip(n, people)},
        benunits={"b": {"members": n, **y(dict(is_married=len(people) == 2 and people[1].get("age", 0) > 17) | (bu or {}))}},
        households={"h": {"members": n, **y(dict(region=region) | (home or {}))}}), reform=reform)
    out = []
    if first:
        sim.calculate(first, year)
    for v in SHOW:
        if v in sim.tax_benefit_system.variables:
            a = np.asarray(sim.calculate(v, year), dtype=float).round(2)
            if a.any():
                out.append(f"{v}={a.tolist()}")
    return f"{name}: " + " ".join(out)


OWN = dict(tenure_type="OWNED_OUTRIGHT", council_tax=1400)


def council(rent, ct=1400):
    return dict(tenure_type="RENT_FROM_COUNCIL", rent=rent, council_tax=ct)


W = "employment_income"
HB = dict(would_claim_housing_benefit=True)


class Scottish(Reform):
    def apply(self):
        class gift_aid_charge(Variable):
            defined_for = "pays_scottish_income_tax"
        self.update_variable(gift_aid_charge)


CASES = dict(
    a1_gross=lambda: show("a1", [{"age": 45, W: 13830, "gift_aid_grossed_up": 1260}, {"age": 45, W: 12569}]),
    a1_net=lambda: show("a1n", [{"age": 45, W: 13830, "gift_aid": 1008}, {"age": 45, W: 12569}]),
    a2=lambda: show("a2", [{"age": 45, W: 11000, "property_income": 3000, "property_rental_income": 3000, "property_finance_costs": 1600}, {"age": 45, W: 14000, "gift_aid_grossed_up": 1000}]),
    a2n=lambda: show("a2n", [{"age": 45, W: 11000, "property_income": 3000, "property_rental_income": 3000, "property_finance_costs": 1600}, {"age": 45, W: 14000, "gift_aid": 800}]),
    b_tax=lambda: show("b1", [{"age": 45, W: 13830, "gift_aid": 1008}, {"age": 45, W: 12569}], reform=Scottish),
    b_chg=lambda: show("b2", [{"age": 45, W: 13830, "gift_aid": 1008}, {"age": 45, W: 12569}], reform=Scottish, first="gift_aid_charge"),
    c=lambda: show("c", [{"age": 72, "state_pension": 11000, W: 300, "gift_aid": 1000}], home=OWN),
    c_trade=lambda: show("c_trade", [{"age": 72, "state_pension": 9000, "self_employment_income": 2000, "gift_aid": 1000}], home=OWN),
    c_trade0=lambda: show("c_trade0", [{"age": 72, "state_pension": 9000, "self_employment_income": 2000}], home=OWN),
    c_wage=lambda: show("c_wage", [{"age": 72, "state_pension": 2000, W: 9000, "gift_aid": 3000}], home=OWN),
    c_wage0=lambda: show("c_wage0", [{"age": 72, "state_pension": 2000, W: 9000}], home=OWN),
    c_hb=lambda: show("c_hb", [{"age": 74, "state_pension": 12000, "private_pension_income": 2000, W: 500, "gift_aid": 2000}], home=council(8000), bu=HB),
    c_hb0=lambda: show("c_hb0", [{"age": 74, "state_pension": 12000, "private_pension_income": 2000, W: 500}], home=council(8000), bu=HB),
    c_hbrep=lambda: show("c_hbrep", [{"age": 74, "state_pension": 12000, "private_pension_income": 2000, W: 500, "gift_aid": 2000, "employment_income_tax_paid": 100}], home=council(8000), bu=HB),
    c_hbrep0=lambda: show("c_hbrep0", [{"age": 74, "state_pension": 12000, "private_pension_income": 2000, W: 500, "employment_income_tax_paid": 100}], home=council(8000), bu=HB),
    **{f"d_{r}": (lambda r=r: show("d_" + r, [{"age": 75, "state_pension": 10004.35, "private_pension_income": 6150.49, "gift_aid": 2417.71}, {"age": 72, "state_pension": 3892.94, "private_pension_income": 2598.42}], region=r, home=council(4719.98), bu=HB)) for r in ("LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND")},
    **{f"d0_{r}": (lambda r=r: show("d0_" + r, [{"age": 75, "state_pension": 10004.35, "private_pension_income": 6150.49}, {"age": 72, "state_pension": 3892.94, "private_pension_income": 2598.42}], region=r, home=council(4719.98), bu=HB)) for r in ("LONDON", "WALES", "SCOTLAND")},
    e_pen=lambda: show("e_pen", [{"age": 72, "state_pension": 1000, "gift_aid": 800}], region="SCOTLAND"),
    e_trade=lambda: show("e_trade", [{"age": 40, "self_employment_income": 1000, "self_employment_gross_receipts": 2000, "gift_aid": 1000}, {"age": 1}], region="SCOTLAND", bu=dict(would_claim_uc=True)),
    f_pension=lambda: show("f_pension", [{"age": 50, W: 10000, "personal_pension_contributions": 2000, "gift_aid": 1000}], home=OWN, bu=dict(would_claim_uc=True)),
    g_col=lambda: show("g_col", [{"age": 72, "state_pension": 13000, "gift_aid": 7200}], year=2022, region="WALES", home=council(6000, 1500), bu=HB),
    g_col0=lambda: show("g_col0", [{"age": 72, "state_pension": 13000}], year=2022, region="WALES", home=council(6000, 1500), bu=HB),
    h_wales=lambda: show("h_wales", [{"age": 60, "private_pension_income": 13000, "self_employment_income": 2000, "gift_aid": 1500}, {"age": 58}], region="WALES", home=council(6000)),
    h_wales0=lambda: show("h_wales0", [{"age": 60, "private_pension_income": 13000, "self_employment_income": 2000}, {"age": 58}], region="WALES", home=council(6000)),
)


@pytest.mark.parametrize("name", CASES)
def test_probe(name):
    try:
        text = CASES[name]()
    except Exception as e:
        text = f"{name}: ERROR {type(e).__name__} {str(e)[:150]}"
    pytest.fail("PROBE " + text, pytrace=False)
