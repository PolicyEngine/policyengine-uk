"""Cold Weather Payment: the winter counts and the means tests.

1. Later winters take the plain average, to two decimals, of the winters with
   a published count: 2015-16 to 2025-26 in England and Wales, and 2019-20 to
   2023-24 in Northern Ireland. Scotland has none from 2022-23, when Winter
   Heating Payment replaced the payment there (SI 1988/1724 reg 1A(8)).
2. The payment is a social fund payment under Part 8 of the Social Security
   Contributions and Benefits Act 1992, which every means test leaves out: SPC
   Regs 2002 reg 15(1)(i), HB (SPC) Regs 2006 reg 29(1)(j)(ix), HB Regs 2006
   Sch 5 para 31, IS Regs 1987 Sch 9 para 31, JSA Regs 1996 Sch 7 para 33 and
   ESA Regs 2008 Sch 8 para 35. UC Regs 2013 reg 66 lists the unearned income
   that counts and doesn't name it. So a colder winter raises household income
   by £25 a period for those who qualify and changes no other award.
3. Income-related Employment and Support Allowance counts the group of the
   person who has the award (reg 1A(3)(e)(ii)): the member of the couple who
   reports it, or, for an award entered directly, one who can claim it.
"""

from itertools import product

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

SYSTEM = CountryTaxBenefitSystem()
PERIODS = "gov.dwp.cold_weather_payment.periods"
ENGLAND_AND_WALES = [
    "NORTH_EAST",
    "NORTH_WEST",
    "YORKSHIRE",
    "EAST_MIDLANDS",
    "WEST_MIDLANDS",
    "EAST_OF_ENGLAND",
    "LONDON",
    "SOUTH_EAST",
    "SOUTH_WEST",
    "WALES",
]
REGIONS = [*ENGLAND_AND_WALES, "SCOTLAND", "NORTHERN_IRELAND"]
YEAR = 2026
MEANS_TESTED = [
    "universal_credit",
    "pension_credit",
    "housing_benefit",
    "council_tax_benefit",
    "income_support",
    "jsa_income",
    "esa_income",
    "child_tax_credit",
    "working_tax_credit",
]


def periods(region, year):
    return SYSTEM.parameters.get_child(f"{PERIODS}.{region}")(f"{year}-04-30")


@pytest.mark.parametrize("region", ENGLAND_AND_WALES)
def test_later_winters_take_the_average_of_the_published_ones(region):
    published = [periods(region, year) for year in range(2015, 2026)]
    assert max(published) > 0
    for year in (2026, 2030, 2040):
        assert periods(region, year) == round(sum(published) / len(published), 2)


def test_northern_ireland_averages_the_winters_with_award_totals():
    published = [periods("NORTHERN_IRELAND", year) for year in range(2019, 2024)]
    average = round(sum(published) / len(published), 2)
    for year in (2015, 2018, 2024, 2026, 2040):
        assert periods("NORTHERN_IRELAND", year) == average


def test_scotland_has_none_once_winter_heating_payment_replaces_it():
    assert periods("SCOTLAND", 2021) > 0
    for year in (2022, 2026, 2040):
        assert periods("SCOTLAND", year) == 0


# Each household's people and region. The first three qualify; the last, a
# working claimant with no disabled child, doesn't.
HOUSEHOLDS = {
    "pensioner": ("NORTH_EAST", [dict(age=75, state_pension=8_000)]),
    "lone_parent": ("WALES", [dict(age=30), dict(age=2)]),
    "limited_capability": (
        "NORTHERN_IRELAND",
        [dict(age=40, is_disabled_for_benefits=True)],
    ),
    "worker": ("LONDON", [dict(age=40, employment_income=8_000)]),
}
QUALIFIES = np.array([1, 1, 1, 0])


def simulate(count):
    """The households in a winter with ``count`` cold periods everywhere."""
    people, benunits, households = {}, {}, {}
    for name, (region, members) in HOUSEHOLDS.items():
        names = [f"{name}_{i}" for i in range(len(members))]
        for person, inputs in zip(names, members):
            people[person] = {key: {YEAR: value} for key, value in inputs.items()}
        benunits[name] = {
            "members": names,
            "would_claim_uc": {YEAR: name != "pensioner"},
        }
        households[name] = {
            "members": names,
            "region": {YEAR: region},
            "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
            "rent": {YEAR: 5_000},
            "council_tax": {YEAR: 1_000},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform={
            f"{PERIODS}.{region}": {f"{YEAR}-01-01.{YEAR}-12-31": count}
            for region in REGIONS
        },
    )


def test_the_payment_is_income_that_no_means_test_counts():
    mild, cold = simulate(0), simulate(4)
    for variable in MEANS_TESTED:
        np.testing.assert_array_equal(
            mild.calculate(variable, YEAR), cold.calculate(variable, YEAR), variable
        )
    assert mild.calculate("pension_credit", YEAR)[0] > 0
    assert (mild.calculate("universal_credit", YEAR)[1:] > 0).all()
    np.testing.assert_array_equal(mild.calculate("cold_weather_payment", YEAR), 0)
    # 4 x £25.
    np.testing.assert_allclose(
        cold.calculate("cold_weather_payment", YEAR), 100 * QUALIFIES
    )
    for income in [
        "household_benefits",
        "household_net_income",
        "hbai_benefits",
        "hbai_household_net_income",
        "gov_spending",
    ]:
        np.testing.assert_allclose(
            cold.calculate(income, YEAR) - mild.calculate(income, YEAR),
            100 * QUALIFIES,
            atol=0.01,
            err_msg=income,
        )


@pytest.mark.parametrize(
    "with_component, expected",
    [("claimant", 25), ("partner", 0), (None, 0)],
)
def test_a_held_award_goes_to_the_member_who_reports_it(with_component, expected):
    """disable_simulated_benefits keeps the reported award of a couple whose
    reports a Universal Credit claim closes. The claimant alone reports it, so
    only the claimant's support component counts (regulation 1A(3)(e)(ii))."""
    people = {
        name: {
            "age": {2025: age},
            "is_claimant_or_partner": {2025: True},
            "esa_income_reported": {2025: reported},
            "esa_includes_support_component": {2025: name == with_component},
        }
        for name, age, reported in [("claimant", 42, 4_000), ("partner", 45, 0)]
    }
    members = list(people)
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {
                "couple": {"members": members, "would_claim_uc": {2025: True}}
            },
            "households": {
                "home": {"members": members, "region": {2025: "NORTH_EAST"}}
            },
        },
        reform={"gov.contrib.policyengine.disable_simulated_benefits": True},
    )
    assert simulation.calculate("esa_income_report_closed", 2025).all()
    assert simulation.calculate("claimant_or_partner_esa_income", 2025)[0] == 4_000
    # One cold period in the North East in 2025-26 x £25.
    assert simulation.calculate("cold_weather_payment", 2025)[0] == expected


# Ages under and over State Pension age in 2025, in both orders.
AGES = [(45, 42), (42, 45), (70, 45), (45, 70), (72, 70)]
# Both sides of the 16-hour limit on a claimant's permitted work and the
# 24-hour limit on a partner's work (ESA Regs 2008 regs 45(4) and 42(1)).
HOURS = [0, 15, 16, 23, 24]


def expected_holder(ages, hours, carer, head):
    """The member (0 or 1) who has an award entered for the couple.

    Work is paid £10 an hour. A claimant can work under 16 hours a week for up
    to £195.50 (reg 45(4), April 2025), so 15 hours, £150, is permitted and 16
    hours isn't."""
    able = [
        i
        for i in (0, 1)
        if ages[i] < 66 and hours[i] < 16 and (hours[1 - i] < 24 or carer == 1 - i)
    ]
    # If work bars both, the shared ESA rule still prefers a working-age payee.
    candidates = able or [i for i in (0, 1) if ages[i] < 66] or [0, 1]
    if head in candidates:
        return head
    return max(candidates, key=lambda i: ages[i])


@pytest.mark.parametrize("components", [(None,), (0, 1)], ids=["default", "entered"])
@pytest.mark.parametrize(
    "region, payment", [("NORTH_EAST", 25), ("NORTHERN_IRELAND", 4.75)]
)
def test_entered_award_uses_the_shared_esa_payee_and_age_fallback(
    region, payment, components
):
    """Every couple has £4,000 entered and no report. The payment turns on the
    holder's support component, or on a member over State Pension age, who
    brings the pensioner premium. With no component entered for anyone, the
    model gives it to the holder."""
    cases = product(
        AGES, product(HOURS, repeat=2), (None, 0, 1), (None, 0, 1), components
    )
    people, benunits, households = {}, {}, {}
    holders, payments = [], []
    for number, (ages, hours, carer, head, component) in enumerate(cases):
        members = [f"person_{number}_{i}" for i in (0, 1)]
        for i, name in enumerate(members):
            people[name] = {
                "age": {2025: ages[i]},
                "is_claimant_or_partner": {2025: True},
                "is_benunit_head": {2025: i == head},
                "is_carer_for_benefits": {2025: i == carer},
                "weekly_hours": {2025: hours[i]},
                "employment_income": {2025: 520 * hours[i]},
            }
            if component is not None:
                people[name]["esa_includes_support_component"] = {2025: i == component}
        benunits[f"couple_{number}"] = {
            "members": members,
            "esa_income": {2025: 4_000},
            "would_claim_uc": {2025: False},
        }
        households[f"home_{number}"] = {"members": members, "region": {2025: region}}
        holder = expected_holder(ages, hours, carer, head)
        holders += [i == holder for i in (0, 1)]
        payments.append(payment * (max(ages) > 66 or component in (None, holder)))
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    np.testing.assert_array_equal(
        simulation.calculate("has_own_esa_award", 2025), holders
    )
    np.testing.assert_allclose(
        simulation.calculate("cold_weather_payment", 2025), payments, atol=0.001
    )
