"""Annual Council Tax Reduction for families without Universal Credit."""

import pytest

from policyengine_uk import Simulation


def household(
    country,
    *,
    pay=0,
    hours=0,
    year=2024,
    wtc=0,
    pension=6000,
    partner=False,
    charges=0,
    **income,
):
    person = dict(
        age=35,
        private_pension_income=pension,
        employment_income=pay,
        weekly_hours=hours,
        council_tax_benefit_reported=100,
        **income,
    )
    people = {"adult": {key: {year: value} for key, value in person.items()}}
    if partner:
        people["partner"] = {"age": {year: 35}}
    if charges:
        people["child"] = {"age": {year: 8}, "childcare_expenses": {year: charges}}
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": list(people),
                    "would_claim_uc": {year: False},
                    "would_claim_tfc": {year: False},
                    "working_tax_credit": {year: wtc},
                    "child_tax_credit": {year: 0},
                }
            },
            "households": {
                "home": {
                    "members": list(people),
                    "country": {year: country},
                    "region": {year: country},
                    "council_tax": {year: 1800},
                    "savings": {year: 0},
                }
            },
        }
    )


@pytest.mark.parametrize("country,weekly", [("SCOTLAND", 90.50), ("WALES", 96.45)])
@pytest.mark.parametrize(
    "inputs,extra,net_pay",
    [
        ({}, 0, 0),
        # £10 weekly covers the £5 base but not another £17.10.
        (dict(pay=520, hours=30, wtc=2000), 2000 - 52 * 17.10, 260),
        (dict(pay=520, hours=30, wtc=400), 0, 260),
        (dict(pay=520, hours=10, wtc=2000), 2000, 260),
        # Enough earnings for both disregards. All the credit counts.
        (dict(pay=2600, hours=30, wtc=2000), 2000, 2600 - 52 * 22.10),
    ],
)
def test_each_income_counts_as_the_table_says(country, weekly, inputs, extra, net_pay):
    sim = household(country, **inputs)
    unearned = 6000 + extra
    assert sim.calculate("council_tax_reduction_working_age_unearned_income", 2024)[
        0
    ] == pytest.approx(unearned, abs=0.01)
    # Both single allowances are below the pension. The taper is 20%.
    assert sim.calculate("council_tax_reduction", 2024)[0] == pytest.approx(
        1800 - 0.2 * (unearned + net_pay - weekly * 52), abs=0.01
    )


@pytest.mark.parametrize(
    "year,weekly", [(2015, 73.10), (2019, 73.10), (2020, 74.35), (2021, 74.70)]
)
def test_scottish_credit_before_2022_retains_main_treatment(year, weekly):
    # Pending the working-age text of SSI 2012/303 Sch 4 para 56 (#2932).
    sim = household("SCOTLAND", year=year, pay=520, hours=30, wtc=2000)
    counted = 6000 + (520 - 5 * 52) + 2000
    assert sim.calculate("council_tax_reduction", year)[0] == pytest.approx(
        1800 - 0.2 * (counted - weekly * 52), abs=0.01
    )


def test_welsh_couple_gets_one_credit_disregard():
    sim = household("WALES", partner=True, pay=520, hours=30, wtc=2000)
    # The couple's £10 weekly base covers all pay.
    assert sim.calculate("council_tax_reduction_working_age_applicable_income", 2024)[
        0
    ] == pytest.approx(6000 + 2000 - 17.10 * 52, abs=0.01)
    assert sim.calculate("council_tax_reduction", 2024)[0] == pytest.approx(
        1800, abs=0.01
    )


def test_welsh_lone_parent_with_childcare():
    sim = household(
        "WALES", year=2021, pension=0, pay=9500, hours=16, charges=7800, wtc=9000
    )
    # £400 left after the £25 weekly base and childcare cannot cover £889.20.
    counted = 9500 - 25 * 52 - 7800 + 9000 - 17.10 * 52
    assert sim.calculate("council_tax_reduction_working_age_applicable_income", 2021)[
        0
    ] == pytest.approx(counted, abs=0.01)
    assert sim.calculate("council_tax_reduction", 2021)[0] == pytest.approx(
        1800, abs=0.01
    )


def test_welsh_childcare_cannot_use_disregarded_credit_again():
    sim = household(
        "WALES",
        year=2021,
        pension=0,
        pay=7800,
        hours=16,
        charges=9000,
        wtc=2000,
        spousal_maintenance_income=10500,
    )
    # £2,500 of charges remain after earnings. Only £1,110.80 of credit
    # counts, so the shortfall cannot reduce the maintenance income.
    maintenance = 10500 - 15 * 52
    assert sim.calculate("council_tax_reduction_working_age_applicable_income", 2021)[
        0
    ] == pytest.approx(maintenance, abs=0.01)
    assert sim.calculate("council_tax_reduction", 2021)[0] == pytest.approx(
        1800 - 0.2 * (maintenance - 8525.40), abs=0.01
    )
