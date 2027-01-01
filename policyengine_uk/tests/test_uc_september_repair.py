"""Synthetic families at the September boundary, and controls."""

import numpy as np
import pytest

from policyengine_uk import Simulation


def families(year, cases, *, reform=None):
    people, units, homes = {}, {}, {}
    for i, (pay, children, loan, region) in enumerate(cases):
        members = []
        for j in range(2 if pay is None else 1):
            name = f"adult{i}_{j}"
            members.append(name)
            people[name] = {
                "age": {year: 40 if pay is None else 35},
                "employment_income": {year: pay or 0},
                "self_employment_income": {year: 3600 if pay is None else 0},
                "student_loan_counted_for_benefits": {year: loan},
            }
        for j, (age, pupil, cost) in enumerate(children):
            name = f"child{i}_{j}"
            members.append(name)
            people[name] = {
                "age": {year: age},
                "current_education": {
                    year: "UPPER_SECONDARY" if pupil else "NOT_IN_EDUCATION"
                },
                "childcare_expenses": {year: cost},
            }
        units[f"unit{i}"] = {
            "members": members,
            "would_claim_uc": {year: True},
            "uc_has_deduction": {year: False},
            "would_claim_council_tax_reduction": {year: True},
        }
        homes[f"home{i}"] = {
            "members": members,
            "region": {year: region},
            "council_tax": {year: 1500},
        }
    return Simulation(
        situation={"people": people, "benunits": units, "households": homes},
        reform=reform,
    )


def childcare_cases(age):
    pupil = (age, True, 0)
    younger = [(7, False, 12600), (5, False, 12600)]
    cases = [
        [pupil, pupil, *younger],
        [pupil, pupil, younger[0]],
        [pupil, *younger],
        [pupil, (age, False, 0), *younger],
        [(18, True, 0), pupil, *younger],
        [pupil, (10, False, 12600), younger[1]],
    ]
    paid = [(age, True, 1200), (7, False, 12000), (5, False, 12000)]
    return [(12000, group, 0, "WALES") for group in cases] + [(6000, paid, 0, "WALES")]


@pytest.mark.parametrize("year", [2025, 2026])
def test_younger_children_keep_childcare(year):
    sim = families(year, childcare_cases(16) + childcare_cases(15))
    # Regs 33-36. 85% of £2,100, capped in 2025 only. One child costs
    # half that. The last family loses £100 of charges after August.
    full = 1768.9400 if year == 2025 else 1785.0000
    both = [full, 892.5000, full, full, full, full]
    expected = [*both, (5 * full + 7 * 1700.0000) / 12, *both, full]
    np.testing.assert_allclose(
        sim.calculate("uc_childcare_element", year) / 12, expected, atol=0.001, rtol=0
    )


def test_no_award_in_any_month_is_no_award_for_the_year():
    # At this pay the reduction is more than the maximum in every month, so
    # Scottish Child Payment and Best Start Foods have nothing to follow.
    leaver = [(16, False, 0), (2, False, 0)]
    pays = [*range(60_000, 90_000, 500), 72_000]
    cases = [(pay, leaver, 0, "SCOTLAND") for pay in pays]
    sim = families(2026, [*cases, (72_000, [(15, False, 0)], 0, "SCOTLAND")])
    for name in ("universal_credit_pre_benefit_cap", "is_uc_entitled"):
        assert not sim.calculate(name, 2026).any(), name
    for name in ("scottish_child_payment", "best_start_foods"):
        assert not sim.calculate(name, 2026).any(), name


def calendar_cases():
    return [
        (pay, [(age, False, 0)], 0, "WALES")
        for age in (16, 15)
        for pay in (None, 21000)
    ]


def test_suspended_floor_and_temporary_increase():
    sim = families(2021, calendar_cases())
    # Five suspended months at £825.53. With pay, £694.01 less
    # round(£980.18 x 63%, 2) = £76.50 for five or six months.
    np.testing.assert_allclose(
        sim.calculate("universal_credit", 2021),
        [4127.6500, 382.5000, 4127.6500, 459.0000],
        atol=0.001,
        rtol=0,
    )
    np.testing.assert_array_equal(
        sim.calculate("num_uc_award_months", 2021), [5, 5, 5, 6]
    )


def test_october_course():
    cases = [(12000, [(age, False, 0)], 7290, "WALES") for age in (16, 15)]
    # Reg 68. July and August pay £617.28, September only for the control.
    np.testing.assert_allclose(
        families(2026, cases).calculate("universal_credit", 2026),
        [1234.5600, 1851.8400],
        atol=0.001,
        rtol=0,
    )


def test_only_crossing_households_are_reassessed(monkeypatch):
    from policyengine_uk.utils import uc_september
    from policyengine_uk.utils.household_subset import HouseholdSubset

    cases = calendar_cases()

    def results():
        sim = families(2021, cases)
        values = [
            sim.calculate(name, 2021)
            for name in (
                "uc_individual_child_element",
                "uc_work_allowance",
                "universal_credit",
            )
        ]
        return sim, values

    sim, small = results()
    branches = [
        branch
        for branch in sim._shared_calculations.values()
        if branch.get_array("uc_pre_september_periods", 2021) is not None
    ]
    assert [b.populations["household"].count for b in branches] == [2, 2]

    from contextlib import nullcontext

    def whole(simulation, name, people):
        return nullcontext(HouseholdSubset(simulation, None, len(people)))

    monkeypatch.setattr(uc_september, "household_subset", whole)
    _, full = results()
    for actual, expected in zip(small, full):
        np.testing.assert_array_equal(actual, expected)
