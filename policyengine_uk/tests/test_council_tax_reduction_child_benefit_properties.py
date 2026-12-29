"""Council Tax Reduction leaves out Child Benefit without Universal Credit.

These tests calculate 2026 Council Tax Reduction awards from actual Child
Benefit claims and family incomes, for pensioners and working-age families in
Great Britain.
Where a pensioner's award lies between the floor and the cap, they check that
excluding Child Benefit raises it by 20% of the Child Benefit.
"""

from copy import deepcopy

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

YEAR = 2026
COUNTRIES = {
    "ENGLAND": ("LONDON", "MAIDSTONE"),
    "SCOTLAND": ("SCOTLAND", "GLASGOW_CITY"),
    "WALES": ("WALES", "CARDIFF"),
}


TAPERED_COUNCILS = ("MERTON", "KINGSTON_UPON_THAMES", "NEWHAM", "WESTMINSTER")


def family(country="ENGLAND", pension=16000, age=70, children=1, council_tax=4000):
    region, authority = COUNTRIES.get(country, ("NORTHERN_IRELAND", "BELFAST"))
    people = {"parent": {"age": {YEAR: age}, "is_parent": {YEAR: True}}}
    people["parent"][
        "state_pension" if age >= 67 else "employment_income_before_lsr"
    ] = {YEAR: pension}
    for index in range(children):
        people[f"child{index}"] = {"age": {YEAR: 9 + index}}
    return {
        "people": people,
        "benunits": {
            "family": {
                "members": list(people),
                "would_claim_pc": {YEAR: False},
                "would_claim_uc": {YEAR: False},
            }
        },
        "households": {
            "home": {
                "members": list(people),
                "region": {YEAR: region},
                "local_authority": {YEAR: authority},
                "tenure_type": {YEAR: "OWNED_OUTRIGHT"},
                "council_tax": {YEAR: council_tax},
                "savings": {YEAR: 0},
            }
        },
    }


def calculate(data, claim, status_first=False):
    data = deepcopy(data)
    for unit in data["benunits"].values():
        unit["would_claim_child_benefit"] = {YEAR: claim}
    sim = Simulation(situation=data)
    first = (
        "council_tax_reduction_pensioner"
        if status_first
        else "council_tax_reduction_applicable_income"
    )
    sim.calculate(first, YEAR)
    names = [
        "child_benefit",
        "council_tax_reduction_pensioner",
        "council_tax_reduction_applicable_income",
        "council_tax_reduction_applicable_amount",
        "council_tax_benefit",
        "council_tax_reduction",
        "household_net_income",
        "in_receipt_of_guarantee_credit",
        "in_receipt_of_savings_credit_only",
    ]
    return {name: np.asarray(sim.calculate(name, YEAR)) for name in names}


@settings(max_examples=4, deadline=None, derandomize=True)
@given(
    st.sampled_from(sorted(COUNTRIES)),
    # Income after tax exceeds the applicable amount, which includes the
    # children's amounts (up to 2 * 109.85 * 52 in Scotland), so the award
    # falls between the floor and the cap, and total income stays under the
    # £35,000 Winter Fuel Payment charge threshold.
    st.integers(30000, 34000),
    st.integers(1, 2),
    st.booleans(),
)
def test_pensioner_ctr_is_invariant_to_actual_child_benefit_claim(
    country, pension, children, status_first
):
    data = family(country, pension, children=children)
    paid = calculate(data, True, status_first)
    unpaid = calculate(data, False, not status_first)
    assert paid["child_benefit"][0] > 0
    assert unpaid["child_benefit"][0] == 0
    assert paid["council_tax_reduction_pensioner"][0]
    assert not paid["in_receipt_of_guarantee_credit"][0]
    assert not paid["in_receipt_of_savings_credit_only"][0]
    np.testing.assert_allclose(
        paid["council_tax_reduction_applicable_income"],
        unpaid["council_tax_reduction_applicable_income"],
        atol=0.01,
        rtol=0,
    )
    np.testing.assert_allclose(
        paid["council_tax_reduction"],
        unpaid["council_tax_reduction"],
        atol=0.01,
        rtol=0,
    )
    # The payable award reaches the household consumer. No other benefit/tax
    # changes in these owner-occupier, no-PC/no-UC, below-HICBC families.
    np.testing.assert_allclose(
        paid["household_net_income"] - unpaid["household_net_income"],
        paid["child_benefit"],
        atol=0.02,
        rtol=0,
    )
    # Named old-law counterfactual: before the exclusion, an interior award
    # counted this cash and lost exactly 20% of it. The new award is not clipped.
    income = unpaid["council_tax_reduction_applicable_income"][0]
    amount = unpaid["council_tax_reduction_applicable_amount"][0]
    liability = 4000
    old_award = max(
        0, liability - 0.2 * max(0, income + paid["child_benefit"][0] - amount)
    )
    assert income > amount and old_award > 0
    assert (
        abs(
            paid["council_tax_reduction"][0]
            - old_award
            - 0.2 * paid["child_benefit"][0]
        )
        < 0.02
    )


def test_working_age_ctr_is_invariant_to_actual_child_benefit_claim():
    # SI 2012/2886 Sch 8 para 66 and the councils' schemes, WSI 2013/3029 Sch
    # 9 para 66 and SSI 2021/249 reg 57(1). Northern Ireland has no council
    # tax, and the income the model shows there still counts Child Benefit.
    for country, authority in [
        ("SCOTLAND", "GLASGOW_CITY"),
        ("WALES", "CARDIFF"),
        ("ENGLAND", "MERTON"),
        ("ENGLAND", "KINGSTON_UPON_THAMES"),
        ("ENGLAND", "NEWHAM"),
        ("ENGLAND", "WESTMINSTER"),
        ("ENGLAND", "OXFORD"),
        ("NORTHERN_IRELAND", "BELFAST"),
    ]:
        age = 70 if country == "NORTHERN_IRELAND" else 40
        data = family(country, 18000, age=age)
        data["households"]["home"]["local_authority"] = {YEAR: authority}
        paid, unpaid = calculate(data, True), calculate(data, False, True)
        assert paid["child_benefit"][0] > 0
        if age == 40:
            assert not paid["council_tax_reduction_pensioner"][0]
        np.testing.assert_allclose(
            paid["council_tax_reduction_applicable_income"]
            - unpaid["council_tax_reduction_applicable_income"],
            paid["child_benefit"] if country == "NORTHERN_IRELAND" else 0,
            atol=0.02,
            rtol=0,
        )
        np.testing.assert_allclose(
            paid["council_tax_reduction"],
            unpaid["council_tax_reduction"],
            atol=0.01,
            rtol=0,
        )
        if authority in TAPERED_COUNCILS:
            # Not vacuous: neither the floor nor the full bill binds, so
            # counting the Child Benefit would lower the award.
            assert 0 < paid["council_tax_reduction"][0] < 4000


def test_own_family_pensioner_mask_and_query_order_ignore_outside_family():
    data = family()
    data["people"].update(
        {
            "other": {"age": {YEAR: 40}, "employment_income_before_lsr": {YEAR: 18000}},
            "other_child": {"age": {YEAR: 7}},
        }
    )
    data["benunits"]["other_family"] = {
        "members": ["other", "other_child"],
        "would_claim_pc": {YEAR: False},
        "would_claim_uc": {YEAR: False},
    }
    data["households"]["home"]["members"] += ["other", "other_child"]
    paid, unpaid = calculate(data, True), calculate(data, False, True)
    np.testing.assert_array_equal(
        paid["council_tax_reduction_pensioner"], [True, False]
    )
    delta = (
        paid["council_tax_reduction_applicable_income"]
        - unpaid["council_tax_reduction_applicable_income"]
    )
    # Neither the pensioner's family nor the working-age one counts it.
    assert (paid["child_benefit"] > 0).all()
    np.testing.assert_allclose(delta, 0, atol=0.02, rtol=0)
    reversed_data = deepcopy(data)
    reversed_data["people"] = dict(reversed(list(data["people"].items())))
    reversed_data["benunits"] = dict(reversed(list(data["benunits"].items())))
    for unit in reversed_data["benunits"].values():
        unit["members"] = list(reversed(unit["members"]))
    reverse = calculate(reversed_data, True, True)
    for name in [
        "child_benefit",
        "council_tax_reduction_pensioner",
        "council_tax_reduction_applicable_income",
        "council_tax_benefit",
    ]:
        np.testing.assert_allclose(reverse[name][::-1], paid[name], atol=0.02, rtol=0)
    np.testing.assert_allclose(
        reverse["council_tax_reduction"],
        paid["council_tax_reduction"],
        atol=0.02,
        rtol=0,
    )
