"""Carried interest under ITTOIA s.23I and TCGA s.103KA from April 2026."""

import numpy as np
import pytest
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.tests.test_carried_interest_trading_income import (
    manager,
    simulate,
    taxes,
)


def test_unrelated_capital_loss():
    totals = [-80_000, 0, 20_000, 100_000]
    people = [manager(0, 100_000, total - 100_000) for total in totals]
    result = taxes(simulate(2026, people), 2026)
    # £72,500 less £12,570 leaves £37,700 and £22,230 in the two bands.
    for name, expected in (
        ("income_tax", 37_700 * 0.20 + 22_230 * 0.40),
        ("ni_class_4", 37_700 * 0.06 + 22_230 * 0.02),
        ("capital_gains_tax", 0),
    ):
        np.testing.assert_allclose(result[name], expected, atol=0.01, rtol=0)


def test_loss_before_the_change():
    result = taxes(simulate(2025, [manager(0, 100_000, -80_000)]), 2025)
    assert result["capital_gains_tax"][0] == pytest.approx(17_000 * 0.32, abs=0.01)
    assert result["ni_class_4"][0] == result["income_tax"][0] == 0


@pytest.mark.parametrize("reverse", [False, True])
def test_separate_people_and_homes(reverse):
    entries = {
        "a": manager(0, 10_000, -10_000),
        "b": manager(0, 0, 20_000),
        "c": manager(0, 0),
    }
    names = ["b", "a", "c"] if reverse else ["a", "b", "c"]
    sim = Simulation(
        situation={
            "people": {n: {k: {2026: v} for k, v in entries[n].items()} for n in names},
            "benunits": {"pair": {"members": names[:2]}, "single": {"members": ["c"]}},
            "households": {"one": {"members": names[:2]}, "two": {"members": ["c"]}},
        }
    )
    profits = sim.calculate("carried_interest_profits", 2026)
    assert dict(zip(names, profits)) == {"a": 7_250, "b": 0, "c": 0}


def test_branch_first_receipt():
    name = "capital_gains_carried_interest"
    root = simulate(
        2026, [{"employment_income": 30_000, "capital_gains_before_response": 20_000}]
    )
    branch = root.get_branch("receipt")
    assert branch.calculate("income_tax", 2026)[0] == 3_486
    branch.get_holder(name).set_input(period(2026), [20_000], branch.branch_name)
    # £14,500 more at 20%, plus £1,930 at 6%.
    assert sum(taxes(branch, 2026).values())[0] == pytest.approx(6_501.80, abs=0.01)
    assert root.calculate("income_tax", 2026)[0] == 3_486


def test_childcare_limit():
    people = {}
    homes = {}
    families = {}
    for i, amount in enumerate([131_072.39, 131_072.40, 131_072.41]):
        parent, child = f"p{i}", f"c{i}"
        inputs = manager(20_072.51, amount, pension_contributions_relief=15_100)
        people[parent] = {k: {2026: v} for k, v in dict(inputs, age=45).items()}
        people[child] = {"age": {2026: 5}, "childcare_expenses": {2026: 8_000}}
        homes[parent] = {"members": [parent, child], "region": {2026: "LONDON"}}
        families[parent] = {"members": [parent, child], "would_claim_uc": {2026: False}}
    sim = Simulation(situation=dict(people=people, households=homes, benunits=families))
    # £131,072.40 x 72.5% + £20,072.51 - £15,100 = £100,000 exactly.
    awards = sim.calculate("tax_free_childcare", 2026)
    np.testing.assert_array_equal(awards.reshape(3, 2).sum(axis=1), [1600, 1600, 0])


def test_direct_earnings():
    # £200 is below even the single claimant's £5 weekly disregard.
    sim = simulate(2026, [manager(w, c) for w in (1_000, 200) for c in (20_000, 0)])
    for name in (
        "housing_benefit_net_earnings",
        "income_support_net_earnings",
        "council_tax_reduction_net_earnings",
        "council_tax_reduction_tax_deduction",
        "legacy_means_test_deducted_income_tax",
        "housing_benefit_applied_standard_earnings_disregard",
        "income_support_earnings_disregard",
        "pension_credit_earnings_disregard",
    ):
        a, b, low, control = sim.calculate(name, 2026)
        assert a == b, name
        assert low == control, name
        if name.endswith("net_earnings"):
            assert a == 1_000
        if name.endswith("disregard"):
            assert low == 200


def test_receipt_boundary():
    values = [-0.01, 0, 0.01, 99.99, 100, 100.01]
    people = [manager(0, v, 100 - v) for v in values]
    sim = simulate(2026, people)
    np.testing.assert_allclose(
        sim.calculate("carried_interest_taxed_as_income", 2026),
        [0, 0, 0.01, 99.99, 100, 100.01],
        atol=0.001,
        rtol=0,
    )


def test_no_trade_receipt_before_2015():
    for year in (2012, 2013, 2014):
        sim = simulate(year, [manager(0, 10_000)])
        assert sim.calculate("carried_interest_taxed_as_income", year)[0] == 0
        assert sim.calculate("carried_interest_profits", year)[0] == 0
