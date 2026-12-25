"""Contributory Employment and Support Allowance worked out from entered facts.

Welfare Reform Act 2007 s. 2 and the Employment and Support Allowance
Regulations 2013 (SI 2013/379) regs. 62 (rates) and 67 (half of a pension above
£85 a week). The rates below are those in reg. 62 on 15 April of each year.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

# Year: main rate, under 25 in the assessment phase, support component and
# work-related activity component.
RATES = {
    2015: (73.10, 57.90, 36.20, 29.05),
    2016: (73.10, 57.90, 36.20, 29.05),
    2017: (73.10, 57.90, 36.20, 0),
    2018: (73.10, 57.90, 37.65, 0),
    2019: (73.10, 57.90, 38.55, 0),
    2020: (74.35, 58.90, 39.20, 0),
    2021: (74.70, 59.20, 39.40, 0),
    2022: (77.00, 61.05, 40.60, 0),
    2023: (84.80, 67.20, 44.70, 0),
    2024: (90.50, 71.70, 47.70, 0),
    2025: (92.05, 72.90, 48.50, 0),
    2026: (95.55, 75.65, 50.35, 0),
}
NATIONS = ("ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND")


def simulate(year, homes, **options):
    """Each home is (nation, [families])."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for h, (nation, families) in enumerate(homes):
        members = []
        for f, family in enumerate(families):
            names = [f"p{h}_{f}_{i}" for i in range(len(family))]
            for name, person in zip(names, family):
                situation["people"][name] = {
                    variable: value if isinstance(value, dict) else {year: value}
                    for variable, value in person.items()
                }
            situation["benunits"][f"b{h}_{f}"] = {"members": names}
            members += names
        situation["households"][f"h{h}"] = {
            "members": members,
            "country": {year: nation},
        }
    return Simulation(situation=situation, **options)


def claimant(support=0, work_related=0, assessment=0, pension=0, age=50, **inputs):
    return {
        "age": age,
        "esa_contrib_use_assessed_award": True,
        "esa_contrib_assessed_conditions_met": True,
        "esa_contrib_assessed_support_group_weeks": support,
        "esa_contrib_assessed_work_related_group_weeks": work_related,
        "esa_contrib_assessed_assessment_phase_weeks": assessment,
        "esa_contrib_assessed_weekly_pension": pension,
        **inputs,
    }


def award(year, *people, nation="ENGLAND", **options):
    """Each person's award, each living alone."""
    homes = [(nation, [[person]]) for person in people]
    return simulate(year, homes, **options).calculate("esa_contrib", year).tolist()


def test_support_group_with_a_pension_in_each_nation():
    homes = [
        (nation, [[claimant(52, pension=105, private_pension_income=105 * 52)]])
        for nation in NATIONS
    ]
    # £92.05 + £48.50 - (£105 - £85) / 2 = £130.55 a week.
    assert simulate(2025, homes).calculate("esa_contrib", 2025).tolist() == (
        pytest.approx([6_788.60] * 4, abs=0.01)
    )


@pytest.mark.parametrize("year", list(RATES))
def test_rates_of_each_group(year):
    main, young, support, work_related = RATES[year]
    awards = award(
        year,
        claimant(support=52),
        claimant(work_related=52),
        claimant(assessment=13),
        # Under 25, the lower rate is for the assessment phase only.
        claimant(assessment=13, age=24),
        claimant(assessment=13, age=25),
        claimant(support=10, work_related=5, assessment=13, age=20),
    )
    assert awards == pytest.approx(
        [
            52 * (main + support),
            52 * (main + work_related),
            13 * main,
            13 * young,
            13 * main,
            10 * (main + support) + 5 * (main + work_related) + 13 * young,
        ],
        abs=0.01,
    )


def test_pension_at_and_around_the_limits():
    awards = award(
        2025,
        *[
            claimant(work_related=1, pension=pension)
            # £85 takes nothing off. A penny more would take off half a penny,
            # which is left out. £86.01 takes off 50p, not 50.5p. £269.10 takes
            # off all £92.05, and more can't make the award negative.
            for pension in (-100, 0, 85, 85.01, 85.02, 86.01, 269.10, 1_000)
        ],
    )
    assert awards == pytest.approx(
        [92.05, 92.05, 92.05, 92.05, 92.04, 91.55, 0, 0], abs=0.001
    )


def test_weeks_are_whole_years_at_most():
    awards = award(
        2025,
        claimant(support=60),
        claimant(support=40, work_related=40, assessment=40),
        claimant(support=-5),
        claimant(),
        claimant(support=52, esa_contrib_assessed_conditions_met=False),
    )
    assert awards == pytest.approx(
        [52 * 140.55, 40 * 140.55 + 12 * 92.05, 0, 0, 0], abs=0.01
    )


def test_reported_award_is_the_default_and_never_added():
    awards = award(
        2025,
        {"age": 50, "esa_contrib_reported": 4_000},
        claimant(support=10, esa_contrib_reported=4_000),
        # Facts without the switch change nothing.
        claimant(support=10, esa_contrib_use_assessed_award=False),
    )
    assert awards == pytest.approx([4_000, 1_405.50, 0], abs=0.01)


def test_income_tax_and_universal_credit_count_the_award():
    pay = 20_000
    homes = [
        ("ENGLAND", [[claimant(support=52, employment_income=pay)]]),
        ("ENGLAND", [[{"age": 50, "employment_income": pay}]]),
    ]
    simulation = simulate(2025, homes)
    tax = simulation.calculate("income_tax", 2025)
    # £140.55 x 52 = £7,308.60, taxed at 20%.
    assert tax[0] - tax[1] == pytest.approx(1_461.72, abs=0.02)
    assert simulation.calculate("uc_unearned_income", 2025).tolist() == pytest.approx(
        [7_308.60, 0], abs=0.02
    )


def test_a_worked_out_award_acts_as_the_same_reported_one():
    amount = 52 * 140.55
    results = []
    for person in (
        claimant(support=52),
        {"age": 50, "esa_contrib_reported": amount},
    ):
        partner = {"age": 45, "employment_income": 9_000}
        lodger = {"age": 30, "employment_income": 15_000}
        simulation = simulate(2025, [("ENGLAND", [[person, partner], [lodger]])])
        results.append(
            [
                simulation.calculate(variable, 2025).tolist()
                for variable in (
                    "income_tax",
                    "universal_credit",
                    "carers_allowance",
                    "household_net_income",
                )
            ]
        )
    for worked_out, reported in zip(*results):
        np.testing.assert_allclose(worked_out, reported, atol=0.05)


def test_weeks_are_paid_only_in_their_own_year():
    simulation = simulate(2025, [("ENGLAND", [[claimant(support=30)]])])
    assert simulation.calculate("esa_contrib", 2025)[0] == pytest.approx(
        30 * 140.55, abs=0.01
    )
    assert simulation.calculate("esa_contrib", 2026)[0] == 0


def test_a_neighbour_who_uses_it_changes_nothing_else():
    home = ("ENGLAND", [[{"age": 50, "esa_contrib_reported": 4_000}]])
    alone = simulate(2025, [home])
    together = simulate(2025, [home, ("WALES", [[claimant(support=52)]])])
    for variable in ("esa", "income_tax", "universal_credit", "household_net_income"):
        assert (
            together.calculate(variable, 2025)[0] == alone.calculate(variable, 2025)[0]
        )


def test_a_reform_of_the_support_component():
    reform = {"gov.dwp.ESA.contrib.support_component": {"2025": 60}}
    assert award(2025, claimant(support=52), reform=reform) == pytest.approx(
        [52 * 152.05], abs=0.01
    )
