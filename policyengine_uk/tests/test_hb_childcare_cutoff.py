"""HB Regulations 2006 regs 27(3) and 28. Constant weekly charges."""

import pytest
from policyengine_core.simulations import Simulation

from policyengine_uk.system import system


def deductions(year, families):
    people, units, households = {}, {}, {}
    for index, family in enumerate(families):
        members = []
        for position, facts in enumerate(family):
            name = f"p{index}_{position}"
            members.append(name)
            adult = facts["age"] >= 18
            people[name] = {
                "is_claimant_or_partner": {year: adult},
                "is_child_or_young_person_for_legacy_benefits": {year: not adult},
                **{key: {year: value} for key, value in facts.items()},
            }
        units[f"b{index}"] = {
            "members": members,
            "housing_benefit_childcare_earnings_limit": {year: 30000},
            "housing_benefit_pension_age_regulations_apply": {year: False},
        }
        households[f"h{index}"] = {"members": members}
    sim = Simulation(
        tax_benefit_system=system,
        situation={"people": people, "benunits": units, "households": households},
    )
    return sim.calculate("housing_benefit_applicable_income_childcare_element", year)


WORKER = dict(age=40, hours_worked=832)


@pytest.mark.parametrize(
    "year,cost,expected", [(2024, 9100, 3675), (2017, 3600, 1453.85)]
)
def test_april_dla(year, cost, expected):
    # 21 Mondays from 6 April until the first Monday in September.
    child = dict(
        age=16,
        months_since_last_birthday=6,
        dla_sc_category="MIDDLE",
        childcare_expenses=cost,
    )
    assert deductions(year, [[WORKER, child]]) == pytest.approx([expected], abs=0.01)


def test_paid_care():
    paid = dict(age=8, childcare_expenses=10400)
    assert deductions(
        2024,
        [
            [WORKER, paid, dict(age=9)],
            [
                WORKER,
                dict(age=8, childcare_expenses=520),
                dict(age=17, childcare_expenses=500),
            ],
            [WORKER, paid, dict(age=15, childcare_expenses=5200)],
        ],
    ) == pytest.approx([9100, 520, 21 * 300 + 31 * 175], abs=0.01)


def test_partner():
    child = dict(age=8, childcare_expenses=520)
    partners = [
        dict(age=39, hours_worked=831),
        dict(age=39, hours_worked=832),
        dict(age=39, dla_m=100),
        dict(age=39, esa_contrib_reported=1000),
        dict(age=39, esa_contrib_reported=1000, esa_includes_support_component=True),
    ]
    for reverse in (False, True):
        families = [[WORKER, partner, child] for partner in partners]
        if reverse:
            families = [family[::-1] for family in families]
        assert deductions(2024, families) == pytest.approx(
            [0, 520, 520, 0, 520], abs=0.01
        )


def test_september_monday():
    # 2 September 2024 and 4 September 2023 were Mondays.
    birthdays = [20080901, 20080902, 20080903, 20070903, 20070904]
    families = [
        [
            WORKER,
            dict(
                age=2024 - dob // 10000,
                date_of_birth=dob,
                pip_m=100,
                childcare_expenses=9100,
            ),
        ]
        for dob in birthdays
    ]
    assert deductions(2024, families) == pytest.approx(
        [3675, 9100, 9100, 0, 3675], abs=0.01
    )


@pytest.mark.parametrize(
    "award",
    [
        "dla",
        "dla_m",
        "pip",
        "pip_dl",
        "child_disability_payment",
        "adult_disability_payment",
        "armed_forces_independence_payment",
    ],
)
def test_award_and_defaults(award):
    child = dict(
        age=15,
        childcare_expenses=9100,
        is_disabled_for_benefits=False,
        is_blind=False,
        date_of_birth=0,
        hours_worked=0,
    )
    families = [[WORKER, {**child, award: value}] for value in (100, 0)]
    assert deductions(2024, families) == pytest.approx([9100, 3675], abs=0.01)


@pytest.mark.parametrize("delta", [-0.01, 0, 0.01])
def test_weekly_caps(delta):
    child = dict(age=8, childcare_expenses=(175 + delta) * 52)
    sibling = dict(age=9, childcare_expenses=125 * 52)
    families = [[WORKER, child], [WORKER, child, sibling]]
    expected = [52 * (limit + min(delta, 0)) for limit in (175, 300)]
    assert deductions(2024, families) == pytest.approx(expected, abs=0.01)


def test_no_award_or_main_phase():
    child = dict(age=8, childcare_expenses=520)
    partners = [
        dict(age=39, uc_limited_capability_for_work=True),
        dict(age=39, esa_contrib_reported=1000),
        dict(age=39, limited_capability_for_work_for_196_days=True),
        dict(age=39, weekly_hours=16.01),
        dict(age=39, weekly_hours=15.99),
    ]
    worker = dict(age=40, weekly_hours=16)
    families = [[worker, partner, child] for partner in partners]
    assert deductions(2024, families) == pytest.approx([0, 0, 520, 520, 0], abs=0.01)


@pytest.mark.parametrize(
    "year,weeks", [(2012, 21), (2013, 21), (2014, 21), (2015, 22), (2030, 21)]
)
def test_mondays_in_tax_year(year, weeks):
    # In 2015 both 6 April and 7 September were Mondays.
    child = dict(age=16, is_disabled_for_benefits=True, childcare_expenses=9100)
    assert deductions(year, [[WORKER, child]]) == pytest.approx([weeks * 175], abs=0.01)
