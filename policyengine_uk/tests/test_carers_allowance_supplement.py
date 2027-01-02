"""Carer's Allowance Supplement: who gets it, how much, the tax on it, and the
means tests that ignore it.

Section 81 of the Social Security (Scotland) Act 2018. The amounts are the
payments that Social Security Scotland has published.
"""

import sys

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system


def simulate(year, homes, country="SCOTLAND", reform=None):
    """Each home is one family: its people, benefit unit and household inputs.
    The first person cares for somebody 40 hours a week."""

    def at(inputs):
        return {key: {year: value} for key, value in inputs.items()}

    people, benunits, households = {}, {}, {}
    for i, (members, benunit, home) in enumerate(homes):
        members = [{"care_hours": 40, "age": 40, **members[0]}, *members[1:]]
        names = [f"p{i}_{j}" for j in range(len(members))]
        people.update({name: at(person) for name, person in zip(names, members)})
        benunits[f"b{i}"] = {"members": names, **at(benunit)}
        households[f"h{i}"] = {"members": names, **at({"country": country, **home})}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


def carer(year, country="SCOTLAND", reform=None, **inputs):
    return simulate(year, [([inputs], {}, {})], country, reform)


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
        # £2,500 + £1,500 covers 52 x £76.75. Both dates give 2 x £270.50.
        (2023, {"carers_allowance": 2_500, "carer_support_payment": 1_500}, 541.00),
        (2024, {"carers_allowance": 0, "carer_support_payment": 2_500}, 288.60),
        (2024, {"carers_allowance": 1_200, "carer_support_payment": 1_200}, 288.60),
        (2025, {"state_pension": 5000}, 0),
        (2025, {"state_pension": 4000}, 587),
        # From 15 March 2026 only Carer's Allowance itself qualifies.
        (2026, {"carers_allowance": 0, "carer_support_payment": 100}, 0),
        (
            2026,
            {"age": 90, "carers_allowance": 52 * 86.45, "carer_support_payment": 0},
            609.30,
        ),
        (2026, {"carers_allowance": 100, "carer_support_payment": 100}, 0),
    ],
)
def test_who_qualifies(year, inputs, expected):
    assert supplement(carer(year, **inputs), year) == pytest.approx(expected)


@pytest.mark.parametrize(
    "year, inputs, expected",
    [
        # 2021-22: £67.60 a week. The dates were 12 April and 11 October 2021.
        (2021, {"carers_allowance": 10 * 67.60}, 0),
        # 26 x £67.60 covers one date. October estimate = 1 x £462.80.
        (2021, {"carers_allowance": 26 * 67.60}, 462.80),
        (2021, {"carers_allowance": 27 * 67.60}, 462.80),
        # 2020-21: from July to April, so October's payment alone.
        (2020, {"carers_allowance": 40 * 67.25}, 230.10),
        # A week at the old rate and 51 at the new one.
        (2021, {"carers_allowance": 67.25 + 51 * 67.60}, 694.20),
        (2021, {"carers_allowance": 52 * 67.60}, 694.20),
        # A full year at £7.60 a week, because State Pension of £60 overlaps.
        (
            2021,
            {"age": 70, "state_pension": 60 * 52, "carers_allowance": 7.60 * 52},
            694.20,
        ),
        # Ten weeks of that balance.
        (
            2021,
            {"age": 70, "state_pension": 60 * 52, "carers_allowance": 7.60 * 10},
            0,
        ),
        # 26 x £81.90 covers one date = 1 x £288.60.
        (2024, {"carers_allowance": 0, "carer_support_payment": 26 * 81.90}, 288.60),
        # 14 weeks of one benefit and then 14 of the other.
        (
            2024,
            {"carers_allowance": 14 * 81.90, "carer_support_payment": 14 * 81.90},
            288.60,
        ),
        (2025, {"carers_allowance": 0, "carer_support_payment": 83.30}, 0),
        # A saved award that ended before 13 April 2026, or an award in England
        # before a move to Scotland; one that ran on into October; a full year.
        (2026, {"carers_allowance": 86.45}, 0),
        (2026, {"carers_allowance": 10 * 86.45}, 0),
        (
            2026,
            {"age": 90, "carers_allowance": 27 * 86.45, "carer_support_payment": 0},
            304.65,
        ),
        (
            2026,
            {"age": 90, "carers_allowance": 52 * 86.45, "carer_support_payment": 0},
            609.30,
        ),
        # A pension of £83.28 a week leaves 2p: 20 weeks of it and a full year.
        (
            2025,
            # 20 weeks cover one date in 22 of 33 positions.
            {"age": 70, "state_pension": 83.28 * 52, "carer_support_payment": 0.40},
            293.50,
        ),
        (
            2025,
            {"age": 70, "state_pension": 83.28 * 52, "carer_support_payment": 1.04},
            587,
        ),
        # Half a year of each beside a pension of £60 a week.
        (
            2024,
            {
                "age": 70,
                "state_pension": 60 * 52,
                "carers_allowance": 21.90 * 26,
                "carer_support_payment": 21.90 * 26,
            },
            577.20,
        ),
    ],
)
@pytest.mark.parametrize("care_hours", [0, 40])
def test_an_entered_award_brings_the_payments_that_it_shows(
    year, inputs, expected, care_hours
):
    # Section 81(2) and (3): each payment needs receipt on its own date. The
    # dates are 26 weeks apart, so 27 weeks cover October's but not always
    # April's.
    sim = carer(year, care_hours=care_hours, **inputs)
    assert supplement(sim, year) == pytest.approx(expected)


@pytest.mark.parametrize(
    "year, rate, april, october",
    [
        # The qualifying dates and the payment for each.
        (2018, 64.60, ("2018-04-16", 221), ("2018-10-15", 221)),
        (2020, 67.25, ("2020-04-13", 460.20), ("2020-10-12", 230.10)),
        (2021, 67.60, ("2021-04-12", 231.40), ("2021-10-11", 462.80)),
        (2025, 83.30, ("2025-04-14", 293.50), ("2025-10-13", 293.50)),
    ],
)
@pytest.mark.parametrize("pension", [0, 60])
def test_no_unbroken_award_ends_further_from_the_law_than_no_payment(
    year, rate, april, october, pension
):
    # Awards of whole weeks from the first Monday after 5 April, in steps of
    # two weeks, beside a pension that is the same in every week.
    monday = np.datetime64(f"{year}-04-06")
    while monday.astype(object).weekday() != 0:
        monday += np.timedelta64(1, "D")
    spans = [(a, b) for a in range(0, 52, 2) for b in range(a, 52, 2)] + [(0, 51)]
    person = {"age": 70, "state_pension": pension * 52}
    benefit = "carers_allowance"
    if year >= 2024:
        person[benefit] = 0
        benefit = "carer_support_payment"
    homes = [
        ([{**person, benefit: (b - a + 1) * (rate - pension)}], {}, {})
        for a, b in spans
    ]
    paid = simulate(year, homes).calculate("carers_allowance_supplement", year)
    due = np.zeros(len(spans))
    for date, payment in (april, october):
        week = (np.datetime64(date) - monday).astype(int) // 7
        due += [payment * (a <= week <= b) for a, b in spans]
    assert (np.abs(paid - due) <= due + 0.01).all()
    assert paid[-1] == pytest.approx(due[-1]) and due[-1] == april[1] + october[1]


@pytest.mark.parametrize("year", range(2018, 2026))
def test_an_award_that_the_model_works_out_brings_both_payments(year):
    # Whatever an overlapping benefit leaves of it, down to a few pence a week.
    homes = [
        ([{"age": age, benefit: weekly * 52}], {}, {})
        for weekly in [0, 20, 60, 62.50, 64.50, 67.20, 75, 81.85, 83.25, 90]
        for age, benefit in [
            (40, "esa_contrib"),
            (40, "maternity_allowance"),
            (70, "state_pension"),
            (85, "state_pension"),
        ]
    ]
    sim = simulate(year, homes)
    awards = sim.calculate("carers_allowance", year) + (
        sim.calculate("carer_support_payment", year) if year >= 2024 else 0
    )
    both = supplement(carer(year), year)
    assert (awards > 0).any() and (awards == 0).any()
    np.testing.assert_allclose(
        sim.calculate("carers_allowance_supplement", year),
        np.where(awards > 0, both, 0),
        atol=0.01,
    )


def test_a_saved_award_for_a_projected_year():
    rate = system.parameters("2027-04-06").gov.dwp.carers_allowance.rate
    awards = [0, 20 * rate, 52 * rate]
    kept = {"age": 90, "carer_support_payment": 0}
    homes = [([{**kept, "carers_allowance": award}], {}, {}) for award in awards]
    paid = simulate(2027, homes).calculate("carers_allowance_supplement", 2027)
    np.testing.assert_allclose(paid, [0, 0, 630.60], atol=0.01)


@pytest.mark.parametrize("due", [0, 231.40, 462.80, 694.20])
def test_the_payments_of_a_part_year_award_can_be_entered(due):
    # Nobody on either date, April alone, October alone and both, in 2021-22.
    # A year of Carer's Allowance is within the personal allowance.
    entered = carer(2021, carers_allowance_supplement=due)
    none = carer(2021, carers_allowance_supplement=0)
    for variable in ("household_benefits", "household_net_income"):
        change = entered.calculate(variable, 2021) - none.calculate(variable, 2021)
        assert change[0] == pytest.approx(due, abs=0.01), variable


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


def test_saved_run_on_has_no_weekly_supplement():
    # SSI 2025/340 reg 6 and Sch 2 para 2. Four weeks of the old award
    # do not bring four weekly supplements of £11.70.
    saved = carer(
        2026,
        care_hours=0,
        carer_support_payment=4 * 86.45,
        carers_allowance_supplement=304.65,
        scottish_carer_supplement=0,
    )
    assert supplement(saved, 2026) == pytest.approx(304.65)
    assert saved.calculate("scottish_carer_supplement", 2026)[0] == 0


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
LEGACY_INCOMES = (
    "income_support_applicable_income",
    "housing_benefit_applicable_income",
)


@pytest.mark.parametrize("country, age", [("ENGLAND", 70), ("WALES", 40)])
def test_signed_tax_is_independent_of_an_unrelated_carer(country, age):
    tax = "income_tax_before_winter_fuel_payment_charge"
    tenant = {
        "age": age,
        "care_hours": 0,
        "state_pension": 0,
        "employment_income": 200,
        "private_pension_income": 15_000,
        tax: -760,
    }
    home = {**COUNCIL_TENANT, "country": country, "rent": 9_000, "council_tax": 1_500}
    scottish_carer = ([{"employment_income": 5_000, tax: 0}], NO_UC, {})
    for others in ([], [scottish_carer]):
        sim = simulate(2025, [([tenant], NO_UC, home), *others])
        # Pay bears £200 / £15,200 of the £760 refund.
        for benefit in ("housing_benefit", "council_tax_reduction"):
            assert sim.calculate(f"{benefit}_net_earnings", 2025)[0] == 210
        assert sim.calculate("housing_benefit_applicable_income", 2025)[0] == 14_990
        if country == "ENGLAND":
            assert sim.calculate("housing_benefit", 2025)[0] == pytest.approx(
                6_932.48, abs=0.01
            )
            # A refund leaves no tax payable to disregard, so the income is the
            # £14,990 of Housing Benefit: £1,500 - 20% x (£14,990 - £11,809.20).
            assert sim.calculate("council_tax_reduction", 2025)[0] == pytest.approx(
                863.84, abs=0.01
            )


def test_projected_tenant_is_not_taxed_on_an_unpaid_weekly_supplement():
    person = {
        "age": 70,
        "care_hours": 35,
        "state_pension": 0,
        "employment_income": 12_570,
        "self_employment_income": 500,
        "private_pension_income": 8_200,
        "savings_interest_income": 6_000,
    }
    home = {**COUNCIL_TENANT, "rent": 9_000, "council_tax": 1_500}
    sim = simulate(2027, [([person], NO_UC, home)])
    assert supplement(sim, 2027) == 0
    assert sim.calculate("scottish_carer_supplement", 2027)[0] == 0
    # £8,200 taxable after the personal and trading allowances, plus
    # £5,000 taxable interest. HB (SPC) reg 33(12) and SPC reg 17(10)(a)
    # use tax payable. With neither CSP nor its supplement paid, the
    # pension is below the allowance and the interest bears no tax without pay.
    tax = 4_102.67 * 0.19 + (8_200 - 4_102.67) * 0.20 + 5_000 * 0.24
    income = 12_570 + 500 + 8_200 - 52 * 5 - tax
    hb = 9_000 - 0.65 * (income - 12_858.66)
    ctr = 1_500 - 0.20 * (income - 13_825.27)
    assert sim.calculate("housing_benefit", 2027)[0] == pytest.approx(hb, abs=0.01)
    assert sim.calculate("council_tax_reduction", 2027)[0] == pytest.approx(
        ctr, abs=0.01
    )


def test_pension_credit_takes_off_no_tax_for_the_weekly_supplement():
    # SPC Regs 2002 reg 15(1)(ri) leaves the supplement out of income, and reg
    # 17(10)(a) disregards tax on income taken into account.
    person = {
        "age": 70,
        "state_pension": 0,
        "employment_income": 6_000,
        "property_income": 12_000,
        "savings_interest_income": 6_000,
    }
    home = {**COUNCIL_TENANT, "rent": 9_000, "council_tax": 1_500}
    paid, unpaid = (
        simulate(2026, [([{**person, **entered}], NO_UC, home)])
        for entered in ({}, {"scottish_carer_supplement": 0})
    )
    # The supplement of £608.40 bears 20%. The rest of the tax, £2,945.41, is
    # what the same person owes without it.
    tax = paid.calculate("income_tax", 2026)[0]
    assert tax == pytest.approx(3_067.09, abs=0.01)
    assert unpaid.calculate("income_tax", 2026)[0] == pytest.approx(
        tax - 608.40 * 0.20, abs=0.01
    )
    # Without pay, rent and interest bear £1,530.91 of that: 19% of £3,925.40
    # and 20% of £3,925.40 of interest above the starting rate and the personal
    # savings allowance. The other £1,414.50 comes off income.
    for sim in (paid, unpaid):
        assert sim.calculate("pension_credit", 2026)[0] == pytest.approx(
            5_424.40 + 2_945.41 - 1_530.91, abs=0.02
        )


def test_housing_benefit_leaves_out_a_weekly_supplement_nobody_pays():
    # Pay above the Carer's Allowance limit: no Carer Support Payment, so no
    # supplement. HB (SPC) Regs 2006 reg 33(12) disregards tax that is payable.
    person = {
        "age": 70,
        "state_pension": 0,
        "employment_income": 12_570,
        "self_employment_income": 500,
        "private_pension_income": 8_200,
        "savings_interest_income": 6_000,
    }
    home = {**COUNCIL_TENANT, "rent": 9_000, "council_tax": 1_500}
    for entered in ({}, {"scottish_carer_supplement": 0}):
        sim = simulate(2026, [([{**person, **entered}], NO_UC, home)])
        assert sim.calculate("scottish_carer_supplement", 2026)[0] == 0
        # Without pay neither CSP nor the supplement is paid. All the tax
        # comes off earnings: 19% × £3,967 + 20% × (£8,200 - £3,967 + £5,000).
        # Income is £21,270 - £260 - £2,600.33 = £18,409.67. HB tapers at
        # 65% above £238 × 52 and CTR at 20% above £256 × 52.
        assert sim.calculate("housing_benefit", 2026)[0] == pytest.approx(
            5_078.1145, abs=0.02
        )
        assert sim.calculate("council_tax_reduction", 2026)[0] == pytest.approx(
            480.4660, abs=0.02
        )


def test_means_tests_leave_out_the_supplement_and_its_tax():
    # Pension £15,000 and Carer's Allowance £81.90 × 52 = £4,258.80 in 2024-25.
    # Tax on those two: 19% of £2,306 and 20% of the next £4,382.80, £1,314.70.
    counted = 15_000 + 4_258.80 - 1_314.70
    pensioner = carer(2024, age=70, state_pension=0, private_pension_income=15_000)
    assert supplement(pensioner, 2024) == pytest.approx(577.20)
    for variable in (
        "pension_credit_income",
        "council_tax_reduction_applicable_income",
    ):
        income = pensioner.calculate(variable, 2024)[0]
        assert income == pytest.approx(counted, abs=0.02), variable
    adult = simulate(
        2024,
        [([{"age": 45, "private_pension_income": 15_000}], NO_UC, COUNCIL_TENANT)],
    )
    for variable in LEGACY_INCOMES:
        income = adult.calculate(variable, 2024)[0]
        assert income == pytest.approx(counted, abs=0.02), variable


def test_wages_carry_the_extra_tax_they_cause():
    # Without the wages this carer's £4,331.60 and £587 are within the personal
    # allowance, so the wages bring all of the tax on the £587: 19% of it. Income
    # Support and Housing Benefit deduct tax taken from pay (IS Regs 1987 reg
    # 36(3)(a); HB Regs 2006 reg 36(3)(a)). The £587 itself isn't counted.
    def income(variable, **entered):
        home = ([{"employment_income": 9_000, **entered}], NO_UC, COUNCIL_TENANT)
        return simulate(2025, [home]).calculate(variable, 2025)[0]

    for variable in LEGACY_INCOMES:
        change = income(variable) - income(variable, carers_allowance_supplement=0)
        assert change == pytest.approx(-587 * 0.19, abs=0.02), variable


@pytest.mark.parametrize(
    "year, benefit",
    [(2025, "carers_allowance_supplement"), (2026, "scottish_carer_supplement")],
)
def test_a_payroll_report_brings_in_no_tax_on_the_supplement(year, benefit):
    # The report covers the tax on the pay. The test deducts the rest of the tax
    # on the pay, the pension and the Carer Support Payment, and none on the
    # supplement, whose tax here is 20% of it.
    home = {
        "employment_income": 6_000,
        "employment_income_tax_paid": 500,
        "private_pension_income": 12_000,
    }

    def simulation(**entered):
        return simulate(year, [([{**home, **entered}], NO_UC, COUNCIL_TENANT)])

    paid, unpaid = simulation(), simulation(**{benefit: 0})
    supplement_tax = paid.calculate(benefit, year)[0] * 0.20
    change = paid.calculate("income_tax", year) - unpaid.calculate("income_tax", year)
    assert change[0] == pytest.approx(supplement_tax, abs=0.02)
    assert supplement_tax > 100
    for variable in LEGACY_INCOMES:
        assert paid.calculate(variable, year)[0] == pytest.approx(
            unpaid.calculate(variable, year)[0], abs=0.02
        ), variable


@pytest.mark.parametrize("year", [2024, 2026])
@pytest.mark.parametrize("pay", ["employment_income", "self_employment_income"])
def test_no_tax_is_left_out_for_a_supplement_that_is_not_paid(year, pay):
    # This carer's pay is over the Carer's Allowance limit. The model prices tax
    # without the pay, and must not add a supplement there that nobody pays.
    home = {"council_tax": 1_500, **COUNCIL_TENANT, "rent": 14_000}

    def simulation(**entered):
        person = {pay: 12_000, "private_pension_income": 9_000, **entered}
        return simulate(
            year,
            [
                ([{"age": 45, **person}], NO_UC, home),
                ([{"age": 70, "state_pension": 0, **person}], NO_UC, home),
            ],
        )

    nothing = {"carers_allowance_supplement": 0, "scottish_carer_supplement": 0}
    calculated, entered = simulation(), simulation(**nothing)
    for variable in nothing:
        assert (calculated.calculate(variable, year) == 0).all()
    for variable in (
        *LEGACY_INCOMES,
        "pension_credit_income",
        "council_tax_reduction_applicable_income",
    ):
        np.testing.assert_allclose(
            calculated.calculate(variable, year),
            entered.calculate(variable, year),
            atol=0.02,
            err_msg=variable,
        )


# Families in Scotland with a carer who pays tax, and the awards they can claim.
WORKER = {"employment_income": 6_000, "private_pension_income": 15_000}
FAMILIES = {
    "worker": ([WORKER], {}),
    "worker without Universal Credit": ([WORKER], NO_UC),
    "carer with a pension": ([{"private_pension_income": 15_000}], NO_UC),
    "carer with a small pension": ([{"private_pension_income": 9_000}], NO_UC),
    # Pay after tax is under the earnings disregard, and limits it.
    "carer with a pension and a little pay": (
        [
            {
                "age": 70,
                "state_pension": 0,
                "private_pension_income": 15_000,
                "employment_income": 900,
            }
        ],
        NO_UC,
    ),
    # Without the pay, the supplement would also use up part of the starting
    # rate for savings. The pay uses up all of it.
    "carer with pay, rent and interest": (
        [
            {
                "age": 67,
                "state_pension": 0,
                "employment_income": 6_000,
                "property_income": 12_000,
                "savings_interest_income": 6_000,
            }
        ],
        NO_UC,
    ),
    "lone parent with tax credits": (
        [
            {
                **WORKER,
                "weekly_hours": 16,
                "working_tax_credit_reported": 1,
                "child_tax_credit_reported": 1,
            },
            {"age": 8},
        ],
        NO_UC,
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
            {"age": 58, "private_pension_income": 10_500, "esa_income_reported": 1},
            {"age": 70, "state_pension": 1_000},
        ],
        NO_UC,
    ),
}
MEANS_TESTED = (
    "income_support_applicable_income",
    "income_support_net_earnings",
    "income_support",
    "jsa_income",
    "esa_income_mixed_age_limit",
    "esa_income",
    "pension_credit_income",
    "pension_credit",
    "housing_benefit_applicable_income",
    "housing_benefit_net_earnings",
    "housing_benefit",
    "tax_credits_current_year_income",
    "tax_credits",
    "uc_unearned_income",
    "uc_earned_income",
    "universal_credit",
    "council_tax_reduction_applicable_income",
    "council_tax_reduction_net_earnings",
    "council_tax_reduction_assessable_capital",
    "council_tax_benefit",
)


def families(year, **entered):
    """All the families in one simulation, with the given inputs for the carers."""
    home = {"council_tax": 1_500, **COUNCIL_TENANT}
    return simulate(
        year,
        [
            ([{**people[0], **entered}, *people[1:]], benunit, home)
            for people, benunit in FAMILIES.values()
        ],
    )


def by_family(simulation, variable, year):
    return np.asarray(
        simulation.calculate(variable, year, map_to="benunit"), dtype=float
    )


@pytest.mark.parametrize(
    "year, benefit",
    [
        (2021, "carers_allowance_supplement"),
        (2024, "carers_allowance_supplement"),
        (2025, "carers_allowance_supplement"),
        (2026, "scottish_carer_supplement"),
    ],
)
def test_no_means_tested_award_moves(year, benefit):
    # SI 2018/872 arts 2 to 7, UC Regulations 2013 reg 66, SI 2002/2006 reg 7,
    # SSI 2012/319 reg 27(1)(j)(xxi) and SSI 2021/249 reg 57(1)(b)(iv). The
    # weekly supplement of 2026-27 has the same treatment.
    paid = families(year)
    unpaid = families(year, **{benefit: 0})
    assert (by_family(paid, benefit, year) > 0).all()
    tax = by_family(paid, "income_tax", year) - by_family(unpaid, "income_tax", year)
    assert (tax > 1).all(), dict(zip(FAMILIES, tax))
    for variable in MEANS_TESTED:
        # Tax credits count amounts under section 28, so the weekly supplement
        # (SI 2002/2006 reg 7(1)(ab)). Awards ended before it began.
        if year == 2026 and variable == "tax_credits_current_year_income":
            continue
        np.testing.assert_allclose(
            by_family(paid, variable, year),
            by_family(unpaid, variable, year),
            atol=0.02,
            err_msg=f"{variable} for {list(FAMILIES)}",
        )
    mixed_age = list(FAMILIES).index("couple either side of State Pension age")
    assert by_family(paid, "esa_income_mixed_age_limit", year)[mixed_age] > 0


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
    expected = None
    for first in ORDER:
        sim = families(year)
        sim.calculate(first, year)
        values = {v: np.asarray(sim.calculate(v, year), dtype=float) for v in ORDER}
        expected = expected or values
        for variable in ORDER:
            np.testing.assert_allclose(
                values[variable],
                expected[variable],
                atol=0.01,
                err_msg=f"{variable} after {first}",
            )


def test_only_supplement_households_reprice_tax(monkeypatch):
    sim = simulate(
        2025,
        [
            ([{"private_pension_income": 15_000}, {"age": 45}], {}, {}),
            ([{"care_hours": 0, "private_pension_income": 15_000}], {}, {}),
        ],
    )
    sizes = []
    original = Simulation.set_input

    def record(self, variable, period, values, *args, **kwargs):
        if variable == "carers_allowance_supplement" and not np.any(values):
            sizes.append(len(values))
        return original(self, variable, period, values, *args, **kwargs)

    monkeypatch.setattr(Simulation, "set_input", record)
    sim.calculate("legacy_means_test_uncounted_benefit_income_tax", 2025)
    # Keep the partner for Marriage Allowance, leave out the unrelated home.
    assert sizes and set(sizes) == {2}


def test_the_supplement_adds_no_level_of_nested_calculation(monkeypatch):
    # A large simulation already comes close to Python's limit of 1,000 nested
    # calls, so pricing the tax on the supplement must not add a branch inside
    # another one.
    run_formula = Simulation._run_formula
    deepest = 0

    def counted(self, *args, **kwargs):
        nonlocal deepest
        frame, depth = sys._getframe(), 0
        while frame:
            frame, depth = frame.f_back, depth + 1
        deepest = max(deepest, depth)
        return run_formula(self, *args, **kwargs)

    monkeypatch.setattr(Simulation, "_run_formula", counted)
    depths = []
    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(5_000)
    try:
        for entered in ({}, {"carers_allowance_supplement": 0}):
            deepest = 0
            families(2019, **entered).calculate("household_net_income", 2019)
            depths.append(deepest)
    finally:
        sys.setrecursionlimit(limit)
    paid, unpaid = depths
    assert paid <= unpaid + 5


def test_supplied_tax_keeps_its_amount_less_the_tax_on_the_supplement():
    supplied = carer(
        2024,
        age=70,
        state_pension=0,
        private_pension_income=15_000,
        income_tax_before_winter_fuel_payment_charge=2_000,
    )
    tax = supplied.calculate("legacy_means_test_income_tax", 2024)[0]
    assert tax == pytest.approx(2_000 - 577.20 * 0.20, abs=0.02)


@pytest.mark.parametrize("tax, counted", [(0, 2_000), (100, 50), (100, 100)])
def test_excluded_tax_cannot_be_negative(tax, counted):
    sim = carer(
        2022,
        age=76,
        state_pension=3_000,
        dividend_income=5_000,
        income_tax_before_winter_fuel_payment_charge=tax,
        legacy_means_test_income_tax=counted,
    )
    # Single guarantee plus carer addition, less State Pension and the
    # balance of Carer's Allowance after the State Pension overlap.
    before_tax = (182.60 + 38.85 - 69.70) * 52
    assert sim.calculate("pension_credit", 2022)[0] == pytest.approx(
        before_tax + min(tax, counted), abs=0.01
    )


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


def test_saved_award_age_and_birthday_cutoffs():
    # Social Security (Scotland) Act 2018 s.81(2)(a), as amended from 15 March
    # 2026 by SSI 2025/340 reg. 1(2) and Sch. 1 para. 2(2): only Carer's
    # Allowance under SSCBA 1992 s.70 by virtue of SI 2002/1457 art. 4
    # qualifies. Art. 4 saved entitlement for someone who had attained 65
    # immediately before 28 October 2002; under SSCBA 1992 s.173, age 65 is
    # attained at the start of the 65th birthday, so 27 October 1937 is the
    # last qualifying birthday and 28 October 1937 is too late.
    # 2026-27: weekly CA £86.45 (27 weeks = £2,334.15; 52 weeks = £4,495.40),
    # half-yearly supplement £304.65, both payments 2 × £304.65 = £609.30.
    # Legal age on 6 October 2026 for 27 and 28 October 1937 is 88; with only a
    # whole age entered, birth_day places the birthday on 6 April, so 89 (6
    # April 1937) is the youngest whole age allowed and 88 (6 April 1938) is
    # one year younger.
    full_2026 = {
        "care_hours": 0,
        "carers_allowance": 4_495.40,
        "carer_support_payment": 0,
    }
    for cases in (
        [
            ({**full_2026, "age": 88, "date_of_birth": 19371027}, 609.30),
            ({**full_2026, "age": 88, "date_of_birth": 19371028}, 0),
        ],
        [
            ({**full_2026, "age": 89}, 609.30),
            ({**full_2026, "age": 88}, 0),
            (
                {
                    "care_hours": 0,
                    "age": 45,
                    "carers_allowance": 2_334.15,
                    "carer_support_payment": 0,
                },
                0,
            ),
            ({**full_2026, "age": 45}, 0),
        ],
    ):
        sim_2026 = simulate(2026, [([inputs], {}, {}) for inputs, _ in cases])
        np.testing.assert_allclose(
            sim_2026.calculate("carers_allowance_supplement", 2026),
            [expected for _, expected in cases],
            atol=0.01,
        )

    # 2027-28: September 2026 CPI 3.5% uprates £304.65 to £315.31275, rounded
    # to the nearest 5p = £315.30, so both payments are 2 × £315.30 = £630.60.
    # Weekly CA is projected to about £89.48 (£4,652.73 for 52 weeks). Legal age
    # on 6 October 2027 for 27 and 28 October 1937 is 89; with only a whole age
    # entered, 90 (6 April 1937) qualifies and 89 (6 April 1938) does not.
    rate_2027 = system.parameters("2027-04-06").gov.dwp.carers_allowance.rate
    full_2027 = {
        "care_hours": 0,
        "carers_allowance": 52 * rate_2027,
        "carer_support_payment": 0,
    }
    for cases in (
        [
            ({**full_2027, "age": 89, "date_of_birth": 19371027}, 630.60),
            ({**full_2027, "age": 89, "date_of_birth": 19371028}, 0),
        ],
        [
            ({**full_2027, "age": 90}, 630.60),
            ({**full_2027, "age": 89}, 0),
        ],
    ):
        sim_2027 = simulate(2027, [([inputs], {}, {}) for inputs, _ in cases])
        np.testing.assert_allclose(
            sim_2027.calculate("carers_allowance_supplement", 2027),
            [expected for _, expected in cases],
            atol=0.01,
        )

    # Both qualifying dates of 2025-26 (14 April and 13 October 2025) come
    # before SSI 2025/340 took effect (15 March 2026), so a
    # 45-year-old with a whole year's award (£83.30 × 52 = £4,331.60) keeps
    # both £293.50 payments (2 × £293.50 = £587.00).
    cases_2025 = [
        (
            {
                "care_hours": 0,
                "age": 45,
                "carers_allowance": 4_331.60,
                "carer_support_payment": 0,
            },
            587,
        ),
        (
            {
                "care_hours": 0,
                "age": 45,
                "carers_allowance": 0,
                "carer_support_payment": 4_331.60,
            },
            587,
        ),
    ]
    sim_2025 = simulate(2025, [([inputs], {}, {}) for inputs, _ in cases_2025])
    np.testing.assert_allclose(
        sim_2025.calculate("carers_allowance_supplement", 2025),
        [expected for _, expected in cases_2025],
        atol=0.01,
    )


def test_two_carers_in_one_run_one_old_enough_and_one_not():
    # Two carers in one simulation in 2026-27 with full-year entered Carer's
    # Allowance (52 × £86.45 = £4,495.40): the one born by 27 October 1937
    # receives 2 × £304.65 = £609.30 and the younger one receives £0.
    award = {"care_hours": 0, "carers_allowance": 4_495.40, "carer_support_payment": 0}
    sim = simulate(
        2026,
        [
            (
                [
                    {**award, "age": 88, "date_of_birth": 19371027},
                    {**award, "age": 45},
                ],
                {},
                {},
            )
        ],
    )
    np.testing.assert_allclose(
        sim.calculate("carers_allowance_supplement", 2026),
        [609.30, 0],
        atol=0.01,
    )


def test_whole_year_margin_in_whole_pence():
    # 2025-26: weekly rate £83.30 (52 weeks = £4,331.60; 26 weeks = £2,165.80),
    # half-yearly supplement £293.50 (October alone £293.50; both £587.00).
    # With State Pension of £83.28/week (52 × £83.28 = £4,330.56), 52 weeks
    # leave £4,331.60 − £4,330.56 = £1.04 (2p × 52). The margin is
    # max(52 × 0.5p, 1% × £1.04) = £0.26, so £1.04 − £0.26 = £0.78 (39 weeks
    # of 2p) is the exact lower whole-year limit and £1.04 + £0.26 = £1.30 is
    # the upper limit. Without an overlapping benefit, 1% of £4,331.60 is
    # £43.316, so £4,331.60 − £43.316 = £4,288.284: £4,288.28 (£43.32 short,
    # > £2,165.80) brings October's £293.50 alone and £4,288.29 (£43.31 short)
    # brings both (£587.00). Also check exact 26p limits at £0.10 (State
    # Pension £4,331.24, leaving £0.36) and £0.20 (State Pension £4,331.14,
    # leaving £0.46), and State Pension £33.33 (leaving £4,298.27, 1% =
    # £42.9827, limit £4,255.2873).
    pension_83_28 = {
        "care_hours": 0,
        "age": 90,
        "state_pension": 83.28 * 52,
        "carers_allowance": 0,
    }
    no_overlap = {"care_hours": 0, "age": 45, "carers_allowance": 0}
    cases_2025 = [
        # 38, 39 and 40 whole weeks at 2p cover October alone in
        # 13/15, 12/14 and 11/13 positions, even inside the margin.
        ({**pension_83_28, "carer_support_payment": 0.76}, 293.50),
        ({**pension_83_28, "carer_support_payment": 0.77}, 0),
        ({**pension_83_28, "carer_support_payment": 0.78}, 293.50),
        ({**pension_83_28, "carer_support_payment": 0.80}, 293.50),
        ({**pension_83_28, "carer_support_payment": 1.30}, 587),
        ({**pension_83_28, "carer_support_payment": 1.31}, 0),
        ({**no_overlap, "carer_support_payment": 4_288.28}, 293.50),
        ({**no_overlap, "carer_support_payment": 4_288.29}, 587),
        ({**no_overlap, "carer_support_payment": 4_288.30}, 587),
        (
            {
                "care_hours": 0,
                "age": 90,
                "state_pension": 4_331.24,
                "carers_allowance": 0,
                "carer_support_payment": 0.09,
            },
            0,
        ),
        (
            {
                "care_hours": 0,
                "age": 90,
                "state_pension": 4_331.24,
                "carers_allowance": 0,
                "carer_support_payment": 0.10,
            },
            587,
        ),
        (
            {
                "care_hours": 0,
                "age": 90,
                "state_pension": 4_331.24,
                "carers_allowance": 0,
                "carer_support_payment": 0.11,
            },
            587,
        ),
        (
            {
                "care_hours": 0,
                "age": 90,
                "state_pension": 4_331.14,
                "carers_allowance": 0,
                "carer_support_payment": 0.19,
            },
            0,
        ),
        (
            {
                "care_hours": 0,
                "age": 90,
                "state_pension": 4_331.14,
                "carers_allowance": 0,
                "carer_support_payment": 0.20,
            },
            587,
        ),
        (
            {
                "care_hours": 0,
                "age": 90,
                "state_pension": 4_331.14,
                "carers_allowance": 0,
                "carer_support_payment": 0.21,
            },
            587,
        ),
        (
            {
                "care_hours": 0,
                "age": 90,
                "state_pension": 33.33,
                "carers_allowance": 0,
                "carer_support_payment": 4_255.28,
            },
            293.50,
        ),
        (
            {
                "care_hours": 0,
                "age": 90,
                "state_pension": 33.33,
                "carers_allowance": 0,
                "carer_support_payment": 4_255.29,
            },
            587,
        ),
    ]
    sim_2025 = simulate(2025, [([inputs], {}, {}) for inputs, _ in cases_2025])
    np.testing.assert_allclose(
        sim_2025.calculate("carers_allowance_supplement", 2025),
        [expected for _, expected in cases_2025],
        atol=0.01,
    )

    # 2023-24 without an overlapping benefit: weekly rate £76.75, 52 weeks =
    # £3,991.00, 1% = £39.91 exact, so £3,991.00 − £39.91 = £3,951.09 is the
    # exact lower limit (half-yearly payment £270.50; both 2 × £270.50 = £541).
    cases_2023 = [
        ({"care_hours": 0, "carers_allowance": 3_951.08}, 270.50),
        ({"care_hours": 0, "carers_allowance": 3_951.09}, 541),
        ({"care_hours": 0, "carers_allowance": 3_951.10}, 541),
    ]
    sim_2023 = simulate(2023, [([inputs], {}, {}) for inputs, _ in cases_2023])
    np.testing.assert_allclose(
        sim_2023.calculate("carers_allowance_supplement", 2023),
        [expected for _, expected in cases_2023],
        atol=0.01,
    )


def test_margin_a_penny_on_each_side_of_an_uneven_limit():
    # 2025-26, 52 weeks = £4,331.60. State Pension of £4,305.59 leaves £26.01
    # and a margin of 26.01p: £25.75 is 26p short, so it is a whole year's, and
    # £25.74 isn't. £4,304.61 leaves £26.99 and a margin of 26.99p: £27.25 is
    # 26p over and £27.26 is 27p over. £4,331.70 is 10p more than the award, so
    # no award is left and 16p can't be a whole year's.
    cases = [
        (4_305.59, 25.74, 0),
        (4_305.59, 25.75, 587),
        (4_304.61, 27.25, 587),
        (4_304.61, 27.26, 0),
        (4_331.70, 0.16, 0),
    ]
    sim = simulate(
        2025,
        [
            (
                [
                    {
                        "care_hours": 0,
                        "age": 90,
                        "state_pension": pension,
                        "carers_allowance": 0,
                        "carer_support_payment": award,
                    }
                ],
                {},
                {},
            )
            for pension, award, _ in cases
        ],
    )
    np.testing.assert_allclose(
        sim.calculate("carers_allowance_supplement", 2025),
        [expected for *_, expected in cases],
        atol=0.01,
    )


def test_pension_paid_for_some_weeks_of_a_worked_out_award():
    # SSI 2023/302 reg 16(2) takes an overlapping benefit off week by week, so
    # a war widow's pension takes nothing off in the weeks it isn't paid for.
    # 2025-26, £83.30 a week, 40 hours of care, awards that the model works out.
    # 1. State Pension 50p a week, war widow's pension £124.61 in one week:
    #    51 × (£83.30 - £0.50) = £4,222.80, both payments, 2 × £293.50 = £587.
    # 2. State Pension £30.93 a week, war widow's pension £52.93 for 25 weeks:
    #    27 × £52.37 = £1,413.99.
    # 3. War widow's pension £100 a week for 25 weeks: 27 × £83.30 = £2,249.10.
    #    For 26 weeks: 26 × £83.30 = £2,165.80.
    # In 2 and 3 nothing is left to pay in 25 or 26 weeks. The dates are 26
    # weeks apart, so 27 of 28 positions of the 25 weeks cover one date, and
    # every position of the 26 weeks does: one payment, £293.50. A pension
    # from 20 April to 11 October 2025 covers neither date and leaves £587.
    # The model has no dates, so entering the supplement settles it.
    homes = [
        (26, 124.61, 1, {}, 4_222.80, 587),
        (1_608.36, 1_323.25, 25, {}, 1_413.99, 293.50),
        (0, 2_500, 25, {}, 2_249.10, 293.50),
        (0, 2_600, 26, {}, 2_165.80, 293.50),
        (0, 2_500, 25, {"carers_allowance_supplement": 587}, 2_249.10, 587),
        (26, 124.61, 1, {"carers_allowance_supplement": 293.50}, 4_222.80, 293.50),
    ]
    for state, widows, weeks, entered, award, expected in homes:
        sim = carer(
            2025,
            age=70,
            state_pension=state,
            war_widows_pension=widows,
            war_widows_pension_weeks=weeks,
            **entered,
        )
        paid = (
            sim.calculate("carers_allowance", 2025)[0]
            + sim.calculate("carer_support_payment", 2025)[0]
        )
        assert paid == pytest.approx(award, abs=0.01)
        assert supplement(sim, 2025) == pytest.approx(expected, abs=0.01)


def test_the_same_weeks_with_an_entered_award():
    # As above, with the award entered: what the pension leaves, or £50 less.
    for award, expected in ((4_222.80, 587), (4_172.80, 293.50)):
        sim = carer(
            2025,
            age=70,
            care_hours=0,
            state_pension=26,
            war_widows_pension=124.61,
            war_widows_pension_weeks=1,
            carers_allowance=0,
            carer_support_payment=award,
        )
        assert supplement(sim, 2025) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "year, april_week, april, october",
    [
        (2018, 2, 221, 221),
        (2019, 2, 226.20, 226.20),
        (2020, 2, 460.20, 230.10),
        (2021, 1, 231.40, 462.80),
        (2022, 1, 245.70, 245.70),
        (2023, 1, 270.50, 270.50),
        (2024, 1, 288.60, 288.60),
        (2025, 2, 293.50, 293.50),
        (2026, 2, 304.65, 304.65),
    ],
)
def test_a_pension_for_part_of_the_year_leaves_the_likeliest_payments(
    year, april_week, april, october
):
    # Section 81(1)-(3). Count starts independently from the first Monday
    # on or after 6 April. October falls 26 weeks after April.
    weeks = list(range(53))
    sim = simulate(
        year,
        [
            (
                [
                    {
                        "age": 70,
                        "care_hours": 40,
                        "state_pension": 0,
                        "war_widows_pension": 100 * n,
                        "war_widows_pension_weeks": n,
                        **(
                            {
                                "age": 90,
                                "carers_allowance": (52 - n) * 86.45,
                                "carer_support_payment": 0,
                            }
                            if year == 2026
                            else {}
                        ),
                    }
                ],
                {},
                {},
            )
            for n in weeks
        ],
    )
    paid = sim.calculate("carers_allowance_supplement", year)
    for n in weeks:
        totals = []
        for start in range(1, 54 - n):
            gap = range(start, start + n)
            totals.append(
                april * (april_week not in gap) + october * (april_week + 26 not in gap)
            )
        # Break ties in favour of the larger total.
        expected = max(totals, key=lambda total: (totals.count(total), total))
        assert paid[n] == pytest.approx(expected, abs=0.01), n


# At 17 weeks 17 April-only and two October-only starts beat 17 with both.
@pytest.mark.parametrize(
    "weeks, expected", [(16, 587), (17, 293.50), (18, 293.50), (49, 293.50), (52, 0)]
)
def test_the_limits_between_two_payments_one_and_none(weeks, expected):
    def paid(pension_weeks):
        sim = carer(
            2025,
            age=70,
            state_pension=0,
            war_widows_pension=100 * pension_weeks,
            war_widows_pension_weeks=pension_weeks,
        )
        return supplement(sim, 2025)

    assert paid(weeks) == pytest.approx(expected, abs=0.01)
    if weeks == 49:
        assert paid(50) == 0


def test_half_year_boundary():
    # Section 81. The dates are 26 weeks apart. At 26 x £81.90
    # an unbroken award includes one date, worth £288.60.
    homes = [
        ([dict(carers_allowance=amount, carer_support_payment=0)], {}, {})
        for amount in (2129.39, 2129.40, 2129.41)
    ]
    sim = simulate(2024, homes)
    assert sim.calculate("carers_allowance_supplement", 2024) == pytest.approx(
        [0.0000, 288.6000, 288.6000], abs=0.001
    )


def test_support_alone_after_october_2023():
    # No earlier allowance on either qualifying date.
    sim = carer(2023, carers_allowance=0, carer_support_payment=2500)
    assert supplement(sim, 2023) == 0.0000
