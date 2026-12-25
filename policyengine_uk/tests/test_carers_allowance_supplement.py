"""Carer's Allowance Supplement: who gets it, how much, the tax on it, and the
means tests that ignore it.

Section 81 of the Social Security (Scotland) Act 2018. The amounts are the
payments that Social Security Scotland has published.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system


def household(year, *people, country="SCOTLAND", reform=None, benunit=None, **home):
    """One family. The first person cares for somebody 40 hours a week."""
    people = [{"care_hours": 40, "age": 40, **people[0]}, *people[1:]]
    names = [f"p{i}" for i in range(len(people))]
    return Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in person.items()}
                for name, person in zip(names, people)
            },
            "benunits": {
                "b": {
                    "members": names,
                    **{key: {year: value} for key, value in (benunit or {}).items()},
                }
            },
            "households": {
                "h": {
                    "members": names,
                    "country": {year: country},
                    **{key: {year: value} for key, value in home.items()},
                }
            },
        },
        reform=reform,
    )


def carer(year, country="SCOTLAND", reform=None, **inputs):
    return household(year, inputs, country=country, reform=reform)


def supplement(simulation, year):
    return simulation.calculate("carers_allowance_supplement", year)[0]


def test_carer_in_scotland_2018():
    sim = carer(2018)
    assert sim.calculate("carers_allowance", 2018)[0] == pytest.approx(64.60 * 52)
    assert supplement(sim, 2018) == pytest.approx(2 * (73.10 - 64.60) * 26)


@pytest.mark.parametrize(
    "year, expected",
    [
        (2017, 0),
        (2019, 2 * 226.20),
        (2020, 460.20 + 230.10),
        (2021, 231.40 + 462.80),
        (2022, 2 * 245.70),
        (2023, 2 * 270.50),
        (2024, 2 * 288.60),
        (2025, 2 * 293.50),
        (2026, 0),
    ],
)
def test_annual_award_at_published_rates(year, expected):
    assert supplement(carer(year), year) == pytest.approx(expected)


@pytest.mark.parametrize(
    "year, inputs, expected",
    [
        (2022, {"country": "ENGLAND"}, 0),
        (2022, {"state_pension": 5000}, 0),
        (2022, {"carers_allowance": 0, "carer_support_payment": 100}, 0),
        # Carer Support Payment began on 19 November 2023, after the
        # qualifying date in October, and qualified from April 2024.
        (2023, {"carers_allowance": 0, "carer_support_payment": 1_500}, 0),
        (2023, {"carers_allowance": 2_500, "carer_support_payment": 1_500}, 541),
        (2024, {"carers_allowance": 0, "carer_support_payment": 1_500}, 577.20),
        (2024, {"carers_allowance": 1, "carer_support_payment": 1}, 577.20),
        (2025, {"state_pension": 5000}, 0),
        (2025, {"state_pension": 4000}, 587),
        # From 15 March 2026 only Carer's Allowance itself qualifies.
        (2026, {"carers_allowance": 0, "carer_support_payment": 100}, 0),
        (2026, {"carers_allowance": 1, "carer_support_payment": 0}, 609.30),
        (2026, {"carers_allowance": 100, "carer_support_payment": 100}, 0),
        (2027, {"carers_allowance": 1, "carer_support_payment": 0}, 630.60),
    ],
)
def test_who_qualifies(year, inputs, expected):
    assert supplement(carer(year, **inputs), year) == pytest.approx(expected)


@pytest.mark.parametrize("entered", [{}, {"carers_allowance": 100}])
def test_ending_the_weekly_supplement_does_not_bring_this_one_back(entered):
    weekly = "gov.social_security_scotland.carer_support_payment.supplement"
    before = carer(2026, **entered)
    after = carer(2026, reform={weekly: {"2026-01-01.2100-12-31": 0}}, **entered)
    assert supplement(before, 2026) == supplement(after, 2026) == 0
    change = after.calculate("household_benefits", 2026) - before.calculate(
        "household_benefits", 2026
    )
    assert change[0] == pytest.approx(-11.70 * 52, abs=0.01)


def test_a_saved_award_can_be_entered():
    # SSI 2025/340 reg 6: Carer Support Payment that was running on after a
    # death or a move on 14 March 2026 still brings this supplement.
    entered = {
        "carer_support_payment": 700,
        "scottish_carer_supplement": 0,
        "care_hours": 0,
    }
    saved = carer(2026, carers_allowance_supplement=304.65, **entered)
    benefits = saved.calculate("household_benefits", 2026)[0]
    assert benefits == pytest.approx(
        carer(2026, **entered).calculate("household_benefits", 2026)[0] + 304.65,
        abs=0.01,
    )


def test_half_years_and_first_projected_uprating():
    amount = system.parameters.gov.social_security_scotland.carers_allowance_supplement.amount
    assert amount("2020-04-01") == 460.20
    assert amount("2020-10-01") == 230.10
    assert amount("2021-04-01") == 231.40
    assert amount("2021-10-01") == 462.80
    # September 2026 CPI: £304.65 × 1.035 = £315.31275, nearest 5p.
    assert amount("2027-04-01") == pytest.approx(315.30)
    assert amount("2027-10-01") == pytest.approx(315.30)


TOTALS = (
    "household_benefits",
    "household_net_income",
    "pre_budget_change_household_net_income",
    "hbai_benefits",
    "hbai_household_net_income",
    "gov_spending",
)


def test_supplement_reaches_household_once():
    paid = carer(2025)
    unpaid = carer(2025, carers_allowance_supplement=0)
    for variable in TOTALS:
        difference = paid.calculate(variable, 2025) - unpaid.calculate(variable, 2025)
        assert difference[0] == pytest.approx(587, abs=0.01), variable


@pytest.mark.parametrize(
    "inputs, tax",
    [
        # 2025-26 Scottish rates: 19% to £15,397, 20% to £27,491, 21% to
        # £43,662 and 42% to £75,000. Carer Support Payment is £4,331.60.
        ({"employment_income": 10_000}, 587 * 0.19),
        ({"employment_income": 6_000, "private_pension_income": 20_000}, 587 * 0.21),
        ({"private_pension_income": 60_000}, 587 * 0.42),
        # 12,570 − 4,331.60 − 587 = 7,651.40 uses the whole allowance.
        ({"private_pension_income": 7_651.40}, 0),
        ({"private_pension_income": 7_751.40}, 100 * 0.19),
        ({"private_pension_income": 8_238.40}, 587 * 0.19),
    ],
)
def test_supplement_is_taxed(inputs, tax):
    # Finance Act 2019 s.12; ITEPA 2003 ss.658(4), 660 Table A and 661(1).
    paid = carer(2025, **inputs)
    unpaid = carer(2025, carers_allowance_supplement=0, **inputs)

    def change(variable):
        return paid.calculate(variable, 2025)[0] - unpaid.calculate(variable, 2025)[0]

    assert change("social_security_income") == pytest.approx(587, abs=0.01)
    assert change("income_tax") == pytest.approx(tax, abs=0.02)
    assert change("household_net_income") == pytest.approx(587 - tax, abs=0.02)
    assert change("pre_budget_change_household_net_income") == pytest.approx(
        587 - tax, abs=0.02
    )


NO_UC = {"would_claim_uc": False}
COUNCIL_TENANT = {"tenure_type": "RENT_FROM_COUNCIL", "rent": 6_000}


def test_means_tests_leave_out_the_supplement_and_its_tax():
    # Pension £15,000 and Carer's Allowance £81.90 × 52 = £4,258.80 in 2024-25.
    # Tax on those two: 19% of £2,306 and 20% of the next £4,382.80, £1,314.70.
    pensioner = household(
        2024, {"age": 70, "state_pension": 0, "private_pension_income": 15_000}
    )
    assert supplement(pensioner, 2024) == pytest.approx(577.20)
    counted = 15_000 + 4_258.80 - 1_314.70
    for variable in (
        "pension_credit_income",
        "council_tax_reduction_applicable_income",
    ):
        income = pensioner.calculate(variable, 2024)[0]
        assert income == pytest.approx(counted, abs=0.02), variable
    # Housing Benefit and Income Support at working age.
    adult = household(
        2024,
        {"age": 45, "private_pension_income": 15_000},
        benunit=NO_UC,
        **COUNCIL_TENANT,
    )
    for variable in (
        "income_support_applicable_income",
        "housing_benefit_applicable_income",
    ):
        income = adult.calculate(variable, 2024)[0]
        assert income == pytest.approx(counted, abs=0.02), variable


# Families in Scotland with a carer, and the awards each could claim.
FAMILIES = {
    "worker": ([{"employment_income": 9_000}], {}),
    "worker without Universal Credit": ([{"employment_income": 9_000}], NO_UC),
    "carer with a pension": ([{"private_pension_income": 15_000}], NO_UC),
    "lone parent with tax credits": (
        [
            {"employment_income": 14_000, "weekly_hours": 30},
            {"age": 8},
        ],
        {**NO_UC, "working_tax_credit_reported": 1, "child_tax_credit_reported": 1},
    ),
    # The supplement takes the carer's income over the personal allowance, so
    # it can change what the couple gain from Marriage Allowance.
    "pensioners with Marriage Allowance": (
        [
            {"age": 70, "state_pension": 0, "private_pension_income": 8_200},
            {"age": 72, "state_pension": 9_000, "private_pension_income": 6_000},
        ],
        {},
    ),
    "couple either side of State Pension age": (
        [
            {"age": 58, "private_pension_income": 9_000, "esa_income_reported": 1},
            {"age": 70, "state_pension": 5_000},
        ],
        NO_UC,
    ),
}
MEANS_TESTED = (
    "income_support_applicable_income",
    "income_support",
    "jsa_income",
    "esa_income_mixed_age_limit",
    "esa_income",
    "pension_credit_income",
    "pension_credit",
    "housing_benefit_applicable_income",
    "housing_benefit",
    "tax_credits_current_year_income",
    "tax_credits",
    "uc_unearned_income",
    "uc_earned_income",
    "universal_credit",
    "council_tax_reduction_applicable_income",
    "council_tax_reduction_assessable_capital",
    "council_tax_benefit",
)


def family(name, year, first=None):
    people, benunit = FAMILIES[name]
    # Tax credits read reports by person.
    benunit = dict(benunit)
    reports = {
        key: benunit.pop(key)
        for key in ("working_tax_credit_reported", "child_tax_credit_reported")
        if key in benunit
    }
    return household(
        year,
        {**people[0], **reports, **(first or {})},
        *people[1:],
        benunit=benunit,
        council_tax=1_500,
        **COUNCIL_TENANT,
    )


@pytest.mark.parametrize("year", [2021, 2024, 2025])
@pytest.mark.parametrize("name", FAMILIES)
def test_no_means_tested_award_moves(name, year):
    # SI 2018/872 arts 2 to 7, UC Regulations 2013 reg 66, SI 2002/2006 reg 7,
    # SSI 2012/319 reg 27(1)(j)(xxi) and SSI 2021/249 reg 57(1)(b)(iv).
    paid = family(name, year)
    unpaid = family(name, year, {"carers_allowance_supplement": 0})
    assert supplement(paid, year) > 0
    taxes = [sim.calculate("income_tax", year).sum() for sim in (paid, unpaid)]
    assert taxes[0] > taxes[1]
    for variable in MEANS_TESTED:
        np.testing.assert_allclose(
            paid.calculate(variable, year),
            unpaid.calculate(variable, year),
            atol=0.02,
            err_msg=variable,
        )


ORDER = (
    "carers_allowance_supplement",
    "scottish_carer_supplement",
    "carers_allowance",
    "carer_support_payment",
    "social_security_income",
    "income_tax",
    "legacy_means_test_income_tax",
    "legacy_means_test_uncounted_income_tax_without_earnings",
    "income_support",
    "esa_income",
    "pension_credit",
    "housing_benefit",
    "tax_credits",
    "universal_credit",
    "council_tax_benefit",
    "household_net_income",
)


@pytest.mark.parametrize("year", [2024, 2025, 2026])
def test_the_order_of_calculation_changes_nothing(year):
    for name in FAMILIES:
        expected = None
        for first in ORDER:
            sim = family(name, year)
            sim.calculate(first, year)
            values = [np.asarray(sim.calculate(v, year), dtype=float) for v in ORDER]
            expected = expected or values
            for variable, value, reference in zip(ORDER, values, expected):
                np.testing.assert_allclose(
                    value, reference, atol=0.01, err_msg=f"{name} {first} {variable}"
                )


def test_supplied_tax_keeps_its_amount_less_the_tax_on_the_supplement():
    people = {"age": 70, "state_pension": 0, "private_pension_income": 15_000}
    supplied = household(
        2024, {**people, "income_tax_before_winter_fuel_payment_charge": 2_000}
    )
    tax = supplied.calculate("legacy_means_test_income_tax", 2024)[0]
    assert tax == pytest.approx(2_000 - 577.20 * 0.20, abs=0.02)


def test_non_dependant_income_bands_count_the_supplement():
    # HB Regs 2006 reg 74(9) and SSI 2021/249 reg 90(9) list what these bands
    # leave out, and this supplement isn't on either list.
    paid = carer(2025)
    unpaid = carer(2025, carers_allowance_supplement=0)
    for variable in (
        "housing_benefit_non_dep_gross_income",
        "council_tax_reduction_non_dep_gross_income",
    ):
        difference = paid.calculate(variable, 2025) - unpaid.calculate(variable, 2025)
        assert difference[0] == pytest.approx(587, abs=0.01), variable


@pytest.mark.parametrize(
    "age, variable",
    [
        (40, "council_tax_reduction_working_age_unearned_income"),
        (70, "council_tax_reduction_applicable_income"),
    ],
)
def test_scottish_ctr_disregards_supplement(age, variable):
    # SSI 2012/319 reg 27(1)(j)(xxi) excludes the payment at pension age, and
    # SSI 2021/249 reg 57(1)(b)(iv) at working age.
    inputs = {"age": age, "carers_allowance": 3500, "private_pension_income": 15000}
    paid = carer(2024, **inputs)
    unpaid = carer(2024, carers_allowance_supplement=0, **inputs)
    assert paid.calculate(variable, 2024)[0] == pytest.approx(
        unpaid.calculate(variable, 2024)[0], abs=0.01
    )
    assert paid.calculate(variable, 2024)[0] > 0
    # SSI 2021/249 Sch 4 para 24(c) disregards recent payments as capital.
    capital = "council_tax_reduction_assessable_capital"
    assert paid.calculate(capital, 2024)[0] == unpaid.calculate(capital, 2024)[0]
