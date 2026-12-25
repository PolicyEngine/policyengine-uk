"""Annual amounts for single 35-year-olds without UC in 2024-25."""

import pytest

from policyengine_uk import Simulation


def household(country, *, pay=0, hours=0, wtc=0, **income):
    person = dict(
        age=35,
        private_pension_income=6000,
        employment_income=pay,
        weekly_hours=hours,
        council_tax_benefit_reported=100,
        **income,
    )
    return Simulation(
        situation={
            "people": {"adult": {key: {2024: value} for key, value in person.items()}},
            "benunits": {
                "family": {
                    "members": ["adult"],
                    "would_claim_uc": {2024: False},
                    "working_tax_credit": {2024: wtc},
                    "child_tax_credit": {2024: 0},
                }
            },
            "households": {
                "home": {
                    "members": ["adult"],
                    "country": {2024: country},
                    "region": {2024: country},
                    "council_tax": {2024: 1800},
                    "savings": {2024: 0},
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


@pytest.mark.parametrize("country,extra", [("SCOTLAND", 0), ("WALES", 1040)])
def test_guaranteed_income_payment(country, extra):
    # £30 weekly less £10 in Wales. Scotland has a closed list.
    sim = household(country, afcs=1560)
    assert sim.calculate("council_tax_reduction_working_age_unearned_income", 2024)[
        0
    ] == pytest.approx(6000 + extra)
    weekly = 90.50 if country == "SCOTLAND" else 96.45
    assert sim.calculate("council_tax_reduction", 2024)[0] == pytest.approx(
        1800 - 0.2 * (6000 + extra - weekly * 52), abs=0.01
    )


def test_welsh_family_cap():
    # Schedule 9 para 40 caps the £10 and £15 together at £20 per week.
    sim = household("WALES", afcs=1560, widowed_parents_allowance=2080)
    assert sim.calculate("council_tax_reduction_working_age_unearned_income", 2024)[
        0
    ] == pytest.approx(6000 + 1560 + 2080 - 52 * 20)
