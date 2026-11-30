from math import inf

import pytest

from policyengine_uk import CountryTaxBenefitSystem


DWP_ELIGIBILITY = "gov.dwp.winter_fuel_payment.eligibility"
HMRC_CHARGE = "gov.hmrc.income_tax.charges.winter_fuel_payment"
BENEFITS = [
    "is_on_income_support",
    "is_on_income_based_jsa",
    "is_on_pension_credit",
    "is_on_income_related_esa",
    "is_on_universal_credit",
]


@pytest.fixture(scope="module")
def parameters():
    return CountryTaxBenefitSystem().parameters


@pytest.mark.parametrize(
    "date,countries,minimum_award,partner_counts,requires_benefits,benefits",
    [
        (
            "2024-09-15",
            ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"],
            inf,
            False,
            False,
            [
                "is_on_pension_credit",
                "is_on_income_based_jsa",
                "is_on_income_related_esa",
            ],
        ),
        (
            "2024-09-16",
            ["ENGLAND", "WALES", "NORTHERN_IRELAND"],
            26,
            True,
            True,
            BENEFITS,
        ),
        (
            "2025-09-14",
            ["ENGLAND", "WALES", "NORTHERN_IRELAND"],
            26,
            True,
            True,
            BENEFITS,
        ),
        (
            "2025-09-15",
            ["ENGLAND", "WALES", "NORTHERN_IRELAND"],
            inf,
            False,
            False,
            BENEFITS,
        ),
        (
            "2026-09-21",
            ["ENGLAND", "WALES", "NORTHERN_IRELAND"],
            inf,
            False,
            False,
            BENEFITS,
        ),
    ],
    ids=[
        "Before the 2024 rules",
        "Start of the 2024 rules",
        "Before the 2025 rules",
        "Start of the 2025 rules",
        "Qualifying week in 2026",
    ],
)
def test_winter_fuel_payment_eligibility_at_commencement_and_qualifying_weeks(
    parameters,
    date,
    countries,
    minimum_award,
    partner_counts,
    requires_benefits,
    benefits,
):
    eligibility = parameters(date).gov.dwp.winter_fuel_payment.eligibility
    assert eligibility.countries == countries
    assert eligibility.minimum_tax_credit_award == minimum_award
    assert eligibility.partner_receipt_counts is partner_counts
    assert eligibility.require_benefits is requires_benefits
    assert eligibility.relevant_benefits == benefits


def test_the_payment_benefit_list_records_both_instruments(parameters):
    benefits = parameters.get_child(f"{DWP_ELIGIBILITY}.relevant_benefits")
    assert [point.instant_str for point in benefits.values_list[:2]] == [
        "2025-09-15",
        "2024-09-16",
    ]


def test_the_charge_threshold_and_exemptions_start_on_6_april(parameters):
    for name in ("income_threshold", "relevant_benefits"):
        parameter = parameters.get_child(f"{HMRC_CHARGE}.{name}")
        assert parameter.values_list[0].instant_str == "2025-04-06"


@pytest.mark.parametrize(
    "date,in_effect",
    [("2025-04-05", False), ("2025-04-06", True), ("2026-04-06", True)],
)
def test_winter_fuel_payment_charge_at_the_start_of_the_tax_year(
    parameters, date, in_effect
):
    charge = parameters(date).gov.hmrc.income_tax.charges.winter_fuel_payment
    assert charge.in_effect is in_effect
    if in_effect:
        assert charge.income_threshold == 35_000
        assert charge.relevant_benefits == BENEFITS
