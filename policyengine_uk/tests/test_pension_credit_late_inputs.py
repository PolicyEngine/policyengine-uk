"""Explicit tax reliefs survive Pension Credit's earnings counterfactuals."""

from copy import deepcopy

import numpy as np
import pytest

from policyengine_uk import Simulation


# b, with no income, can give up 1,260 of allowance to a. An election that
# gives a the reduction cuts b's allowance to 11,310 (ITA 2007 s. 55B(1),
# (6)). A supplied allowance cannot take that cut, so the model makes no
# election for b: with 12,570 supplied, none is made. Supplying the amount b
# gave up records one; the second case also supplies the 11,310 it leaves.
ELECTIONS = {
    "allowances_alone": ({"a": 20_000, "b": 12_570}, None, 400, 6_238.20),
    "with_the_election": ({"a": 20_000, "b": 11_310}, 1_260, 148, 5_986.20),
}


@pytest.mark.parametrize("election", list(ELECTIONS))
@pytest.mark.parametrize("late", [False, True])
def test_explicit_allowances_keep_couple_award_flat(late, election):
    # Both get AA: either one qualifies the couple for the £20/week higher
    # disregard, and together they give two severe disability additions, so
    # the guarantee is (363.25 + 2 x 86.05) x 52 = £27,838.20.
    # The explicit £20,000 allowance leaves £400 pension tax, or £148 after
    # the £252 Marriage Allowance reduction; £1,000 wages adds £200 tax and
    # £800 net earnings, all ignored. PC income therefore stays £22,000 less
    # that tax (£21,600 or £21,852), and PC £6,238.20 or £5,986.20.
    allowances, relinquished, pension_tax, award = ELECTIONS[election]
    situation = {
        "people": {
            "a": {
                "age": {"2026": 70},
                "private_pension_income": {"2026": 22_000},
                "attendance_allowance": {"2026": 3_000},
            },
            "b": {"age": {"2026": 70}, "attendance_allowance": {"2026": 3_000}},
        },
        "benunits": {"b": {"members": ["a", "b"], "would_claim_pc": {"2026": True}}},
        "households": {"h": {"members": ["a", "b"]}},
    }
    awards = []
    for wages, expected_tax, expected_disregard in [(0, 0, 0), (1_000, 200, 800)]:
        data = deepcopy(situation)
        data["people"]["a"]["employment_income"] = {"2026": wages}
        if not late:
            for name, allowance in allowances.items():
                data["people"][name]["personal_allowance"] = {"2026": allowance}
            if relinquished is not None:
                data["people"]["b"]["marriage_allowance_relinquished"] = {
                    "2026": relinquished
                }
        sim = Simulation(situation=data)
        if late:
            sim.set_input("personal_allowance", 2026, list(allowances.values()))
            if relinquished is not None:
                sim.set_input(
                    "marriage_allowance_relinquished", 2026, [0, relinquished]
                )
        assert sim.calculate("is_pension_credit_eligible", 2026)[0]
        assert sim.calculate("pension_credit_employment_income_tax", 2026)[
            0
        ] == pytest.approx(expected_tax)
        assert sim.calculate("pension_credit_earnings_disregard", 2026)[
            0
        ] == pytest.approx(expected_disregard)
        assert sim.calculate("pension_credit_income", 2026)[0] == pytest.approx(
            22_000 - pension_tax
        )
        awards.append(sim.calculate("pension_credit", 2026)[0])
        np.testing.assert_array_equal(
            sim.calculate("personal_allowance", 2026), list(allowances.values())
        )
        assert sim.calculate("makes_marriage_allowance_election", 2026).tolist() == [
            False,
            relinquished is not None,
        ]
        assert sim.branches == {}
    assert awards == pytest.approx([award, award], abs=0.01)


def test_late_single_person_allowance_survives_counterfactual():
    # £18,000 pension is below the explicit £20,000 allowance. With £10,000
    # wages, £8,000 is taxed at 20%: the entire £1,600 is caused by employment.
    sim = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2026": 75},
                    "private_pension_income": {"2026": 18_000},
                    "employment_income": {"2026": 10_000},
                }
            },
            "benunits": {"b": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "country": {"2026": "ENGLAND"}}},
        }
    )
    sim.set_input("personal_allowance", 2026, [20_000])
    assert sim.calculate("income_tax", 2026)[0] == pytest.approx(1_600)
    assert (
        sim.calculate("pension_credit_income_tax_without_employment_income", 2026)[0]
        == 0
    )
    assert sim.calculate("pension_credit_employment_income_tax", 2026)[
        0
    ] == pytest.approx(1_600)
    np.testing.assert_array_equal(sim.calculate("personal_allowance", 2026), [20_000])
    assert sim.branches == {}
