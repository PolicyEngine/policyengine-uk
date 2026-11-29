from policyengine_uk.model_api import max_, min_, where

PART_2_CAPITAL_SCHEDULES = (
    "https://www.legislation.gov.uk/uksi/2002/1792/schedule/V/part/II",
    "https://www.legislation.gov.uk/uksi/2006/214/schedule/6/part/2",
    "https://www.legislation.gov.uk/uksi/2012/2885/schedule/6/part/2",
    "https://www.legislation.gov.uk/wsi/2013/3029/schedule/5/part/2",
    "https://www.legislation.gov.uk/ssi/2012/319/schedule/4/part/2",
)


def part_2_capital_income_components(person, period):
    """Return the Part 2 income outside and within private pension income."""
    income = max_(0, person("part_2_capital_income", period))
    private_pension_share = min_(
        income, max_(0, person("part_2_capital_income_in_private_pension", period))
    )
    private_pension = min_(
        private_pension_share, max_(0, person("private_pension_income", period))
    )
    other_reported_income = sum(
        max_(0, person(source, period))
        for source in (
            "miscellaneous_income",
            "other_investment_income",
            "property_income",
            "savings_interest_income",
            "dividend_income",
        )
    )
    other_income = min_(income - private_pension_share, other_reported_income)
    return other_income, private_pension


def part_2_capital_total(benunit, period, members, *, wales=None):
    """Sum the Part 2 values of the people the claim covers."""
    person = benunit.members
    value = max_(0, person("part_2_capital_value", period))
    welsh_share = min_(
        value, max_(0, person("welsh_ctr_equitable_life_capital", period))
    )
    shared = benunit.sum((value - welsh_share) * members)
    if wales is None:
        return shared
    return where(wales, benunit.sum(value * members), shared)


def part_2_capital_income_adjustment(benunit, period, members, value):
    """Adjust income that already includes the family's private pensions."""
    other_income, private_pension = part_2_capital_income_components(
        benunit.members, period
    )
    # The HB and CTR income schedules disregard actual income from Part 2
    # capital when its total value does not exceed £10,000.
    return where(
        value > 10_000,
        benunit.sum(other_income * members),
        -benunit.sum(private_pension * members),
    )


def pension_credit_capital_overrides_part_2(benunit, period):
    """Whether Pension Credit passports capital or supplies its recorded value."""
    return benunit("in_receipt_of_guarantee_credit", period) | (
        benunit("in_receipt_of_savings_credit_only", period)
        & (benunit("pension_credit_reported_capital", period) >= 0)
    )
