"""An income-related ESA award that disable_simulated_benefits holds stays with
the person who reported it in the dataset year.

The reform pays the dataset year's reported award in every later year. Winter
Heating Payment (SSI 2023/16 reg 4(3)(e)(ii)) and the Cold Weather Payment (SI
1988/1724 reg 1A(3)(e)(ii)) ask about the group of the person whose award it
is, so a later year's reports must not move the award to somebody else.

Each household is a couple: "younger", 42, and "elder", 45, who is the head.
Neither works and there are no children, premiums or Universal Credit, so only
the support component of the person with the award can qualify them. In Scotland
the couple gets the Winter Heating Payment, and in the North East of England
£25 for one cold period.
"""

from itertools import product

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

YEARS = (2023, 2024, 2025)
# Regulation 9 of SSI 2023/16, as it stood in each winter.
WINTER_HEATING = {2023: 55.05, 2024: 58.75, 2025: 59.75}
COLD_PERIOD = 25
FROZEN = {"gov.contrib.policyengine.disable_simulated_benefits": True}
MEMBERS = ("younger", "elder")

# Who reports an award in 2023, 2024 and 2025.
REPORTERS = {
    "the same person every year": ("younger", "younger", "younger"),
    "the other person later": ("younger", "elder", "elder"),
    "nobody later": ("younger", "", ""),
    "nobody, then the other person": ("younger", "", "elder"),
    "both later": ("younger", "younger elder", "younger elder"),
    "the elder, then the younger": ("elder", "younger", "younger"),
    "the elder, then nobody": ("elder", "", ""),
    "both, then one": ("younger elder", "elder", "younger"),
    "both, then nobody": ("younger elder", "", ""),
}


def person(age, reports, couple=None, **inputs):
    """A person who reports £4,000 in each year that ``reports`` marks true."""
    couple = couple or [True] * len(reports)
    return [
        {
            "age": age,
            "is_claimant_or_partner": in_couple,
            "esa_income_reported": 4_000.0 if report else 0.0,
            **inputs,
        }
        for report, in_couple in zip(reports, couple)
    ]


def simulate(families, years=YEARS, reform=FROZEN, **benunit_inputs):
    """One simulation of every family, each a region and its people. The data
    cover ``years``, so the first of them is the dataset year."""

    def frames(i, year):
        people = [
            {
                "person_id": 10 * family + j,
                "person_benunit_id": family,
                "person_household_id": family,
                "current_education": "NOT_IN_EDUCATION",
                **member[i],
            }
            for family, (_, members) in enumerate(families, start=1)
            for j, member in enumerate(members)
        ]
        ids = range(1, len(families) + 1)
        return UKSingleYearDataset(
            person=pd.DataFrame(people),
            benunit=pd.DataFrame({"benunit_id": ids, **benunit_inputs}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "region": [region for region, _ in families],
                    "cold_weather_payment_periods": 1.0,
                }
            ),
            fiscal_year=year,
        )

    dataset = UKMultiYearDataset(
        datasets=[frames(i, year) for i, year in enumerate(years)]
    )
    return Simulation(dataset=dataset, reform=reform)


def payment(simulation, region, year):
    name = "winter_heating_payment" if region == "SCOTLAND" else "cold_weather_payment"
    return simulation.calculate(name, year)


def amount(region, year):
    return WINTER_HEATING[year] if region == "SCOTLAND" else COLD_PERIOD


@pytest.mark.parametrize("claims_uc", [False, True])
@pytest.mark.parametrize("region", ["SCOTLAND", "NORTH_EAST"])
def test_the_dataset_years_reporter_keeps_the_award(region, claims_uc):
    # A Universal Credit claim closes both members' reports (claims_uc); the
    # reform still pays the award.
    cases = list(product(REPORTERS, MEMBERS))
    families = [
        (
            region,
            [
                person(
                    age,
                    [name in year.split() for year in REPORTERS[story]],
                    esa_includes_support_component=name == with_component,
                )
                for name, age in zip(MEMBERS, (42, 45))
            ],
        )
        for story, with_component in cases
    ]
    simulation = simulate(families, would_claim_uc=claims_uc)
    closed = simulation.calculate("esa_income_report_closed", 2025)
    assert (closed == claims_uc).all()
    for year in YEARS:
        award = simulation.calculate("claimant_or_partner_esa_income", year)
        paid = payment(simulation, region, year)
        for case, held, value in zip(cases, award, paid):
            story, with_component = case
            reporters = REPORTERS[story][0].split()
            assert held == 4_000 * len(reporters), (case, year)
            # Where both reported it, either could have it, and both count.
            expected = amount(region, year) * (with_component in reporters)
            assert value == pytest.approx(expected, abs=0.01), (case, year)


def test_the_award_and_the_assumed_component_stay_with_the_same_person():
    # No support component is entered, so the model assumes one for whoever
    # has had an award of their own.
    stories = [name for name in REPORTERS if " " not in REPORTERS[name][0]]
    simulation = simulate(
        [
            (
                "SCOTLAND",
                [
                    person(age, [name in y.split() for y in REPORTERS[story]])
                    for name, age in zip(MEMBERS, (42, 45))
                ],
            )
            for story in stories
        ],
        would_claim_uc=False,
    )
    expected = [name == REPORTERS[story][0] for story in stories for name in MEMBERS]
    for year in YEARS:
        for variable in (
            "is_on_income_related_esa",
            "has_own_esa_award",
            "esa_includes_support_component",
        ):
            found = simulation.calculate(variable, year).tolist()
            assert found == expected, (variable, year)
        assert simulation.calculate("winter_heating_payment", year) == pytest.approx(
            WINTER_HEATING[year], abs=0.01
        )


@pytest.mark.parametrize("worker", MEMBERS)
def test_where_both_reported_it_each_years_work_decides(worker):
    # Both reported an award in 2023 and nobody does later. The reports don't
    # say whose it is. From 2024 one of them earns £10,400 a year from 20 hours
    # a week, so only the other can be the claimant (Welfare Reform Act 2007
    # Sch 1 para 6(1)(e)).
    def member(name, age, with_component):
        years = person(
            age,
            [True, False, False],
            esa_includes_support_component=name == with_component,
        )
        for i, year in enumerate(years):
            works = name == worker and i > 0
            year["weekly_hours"] = 20.0 if works else 0.0
            year["employment_income"] = 10_400.0 if works else 0.0
        return years

    simulation = simulate(
        [
            (
                "SCOTLAND",
                [member(name, age, component) for name, age in zip(MEMBERS, (42, 45))],
            )
            for component in MEMBERS
        ],
        would_claim_uc=False,
    )
    for year in YEARS:
        counts = [year == 2023 or component != worker for component in MEMBERS]
        assert simulation.calculate("winter_heating_payment", year) == pytest.approx(
            WINTER_HEATING[year] * np.array(counts), abs=0.01
        )


@pytest.mark.parametrize("with_component", MEMBERS)
def test_the_couple_is_the_one_of_the_year(with_component):
    # The reform holds the reports of whoever is in the couple that year. In
    # the first family the younger member had their own award in 2023 and joins
    # the couple in 2024. In the second they leave it in 2024, and take the
    # award with them: the elder's own report in 2025 adds none. An adult
    # outside the couple gets no payment of their own here.
    def family(couple, elder_reports):
        return (
            "SCOTLAND",
            [
                person(
                    42,
                    [True, False, False],
                    couple=couple,
                    esa_includes_support_component=with_component == "younger",
                ),
                person(
                    45,
                    elder_reports,
                    esa_includes_support_component=with_component == "elder",
                ),
            ],
        )

    simulation = simulate(
        [
            family([False, True, True], [False, False, True]),
            family([True, False, False], [False, False, True]),
        ],
        would_claim_uc=False,
    )
    in_couple = {2023: [False, True], 2024: [True, False], 2025: [True, False]}
    for year in YEARS:
        together = np.array(in_couple[year])
        award = simulation.calculate("claimant_or_partner_esa_income", year)
        assert award.tolist() == (4_000 * together).tolist()
        expected = WINTER_HEATING[year] * together * (with_component == "younger")
        assert simulation.calculate("winter_heating_payment", year) == pytest.approx(
            expected, abs=0.01
        )


def test_an_outside_adult_keeps_the_award_the_reform_holds():
    # A grown-up child of 25 with an award in 2023 and no later report is still
    # on it. One who reports only later has no award: the reform holds only
    # their parent's. In England each award brings its own payment.
    def family(child_reports):
        return (
            "NORTH_EAST",
            [
                person(55, [True] * 3, esa_includes_support_component=False),
                person(
                    25,
                    child_reports,
                    couple=[False] * 3,
                    esa_includes_support_component=True,
                ),
            ],
        )

    simulation = simulate(
        [family([True, False, False]), family([False, True, True])],
        would_claim_uc=False,
    )
    for year in YEARS:
        assert simulation.calculate("esa_income", year).tolist() == [8_000, 4_000]
        assert simulation.calculate("is_on_income_related_esa", year).tolist() == [
            True,
            True,
            True,
            False,
        ]
        assert simulation.calculate("cold_weather_payment", year).tolist() == [25, 0]


def test_a_saved_award_outlasts_the_abolition():
    # SI 2025/1148 art 3A(2) keeps an award with an appointee after 1 July 2026.
    # The person who reported it in 2025 has the saving, and nobody reports it
    # in 2026. £62 is regulation 9's amount from 2026.
    years = (2025, 2026)
    simulation = simulate(
        [
            (
                "SCOTLAND",
                [
                    person(
                        42,
                        [True, False],
                        esa_includes_support_component=True,
                        esa_income_appointee_saving=saved,
                    ),
                    person(
                        45,
                        [False] * 2,
                        esa_includes_support_component=False,
                        esa_income_appointee_saving=False,
                    ),
                ],
            )
            for saved in (True, False)
        ],
        years,
        would_claim_uc=False,
    )
    assert simulation.calculate("winter_heating_payment", 2026) == pytest.approx(
        [62, 0], abs=0.01
    )


def test_an_award_entered_directly_follows_each_years_reports():
    # Without the reform, an entered award belongs to whoever reports it that
    # year, or to the head where nobody does.
    def family(with_component):
        return (
            "SCOTLAND",
            [
                person(
                    age,
                    reports,
                    esa_includes_support_component=name == with_component,
                )
                for name, age, reports in (
                    ("younger", 42, [True, False, True]),
                    ("elder", 45, [False, False, False]),
                )
            ],
        )

    simulation = simulate(
        [family("younger"), family("elder")],
        reform=None,
        would_claim_uc=False,
        universal_credit=0,
        claimant_or_partner_esa_income=4_000,
    )
    for year, expected in {2023: [1, 0], 2024: [0, 1], 2025: [1, 0]}.items():
        assert simulation.calculate("winter_heating_payment", year) == pytest.approx(
            np.array(expected) * WINTER_HEATING[year], abs=0.01
        )


def test_a_family_with_no_held_award_keeps_its_reports():
    # Nobody reports an award in 2023, so the reform holds none and leaves the
    # later report alone, and the couple gets nothing.
    simulation = simulate(
        [
            (
                "SCOTLAND",
                [
                    person(42, [False, True, True]),
                    person(45, [False] * 3),
                ],
            )
        ],
        would_claim_uc=False,
    )
    assert simulation.calculate("esa_income_reported", 2025).tolist() == [4_000, 0]
    assert simulation.calculate("has_own_esa_award", 2025).tolist() == [True, False]
    assert simulation.calculate("winter_heating_payment", 2025)[0] == 0
