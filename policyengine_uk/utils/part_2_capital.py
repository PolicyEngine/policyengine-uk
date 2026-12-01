from policyengine_uk.model_api import max_, min_, where

PART_2_CAPITAL_SCHEDULES = (
    "https://www.legislation.gov.uk/uksi/2002/1792/schedule/V/part/II",
    "https://www.legislation.gov.uk/uksi/2006/214/schedule/6/part/2",
    "https://www.legislation.gov.uk/uksi/2012/2885/schedule/6/part/2",
    "https://www.legislation.gov.uk/wsi/2013/3029/schedule/5/part/2",
    "https://www.legislation.gov.uk/ssi/2012/319/schedule/4/part/2",
)


def part_2_capital_income_components(person, period, counted_sources=()):
    """Return additional Part 2 income, its pension share and its disregard."""
    income = max_(0, person("part_2_capital_income", period))
    private_pension_share = min_(
        income, max_(0, person("part_2_capital_income_in_private_pension", period))
    )
    private_pension = min_(
        private_pension_share, max_(0, person("private_pension_income", period))
    )
    other_sources = {
        source: max_(0, person(source, period))
        for source in (
            "miscellaneous_income",
            "other_investment_income",
            "property_income",
            "savings_interest_income",
            "dividend_income",
        )
    }
    other_tag = income - private_pension_share
    matched_other_income = min_(other_tag, sum(other_sources.values()))
    disregarded = min_(
        max_(0, person("part_2_capital_income_disregarded", period)),
        matched_other_income + private_pension,
    )
    # The aggregate tag can match an unlisted source even if the actual
    # receipt sits in a listed source. Only the extra-income pool excludes
    # sources the means test already counts.
    other_income = min_(
        other_tag,
        sum(
            value
            for source, value in other_sources.items()
            if source not in counted_sources
        ),
    )
    return other_income, private_pension, disregarded


def part_2_capital_total(benunit, period, members, *, wales=None):
    """Sum the Part 2 values of the people the claim covers."""
    person = benunit.members
    total = benunit.sum(max_(0, person("part_2_capital_value", period)) * members)
    if wales is not None:
        total += where(wales, equitable_life_capital_total(benunit, period, members), 0)
    return total


def equitable_life_capital_total(benunit, period, members):
    """Sum retained Equitable Life payments for the people the claim covers."""
    return benunit.sum(
        max_(0, benunit.members("equitable_life_payment_capital", period)) * members
    )


def part_2_capital_income_adjustment(benunit, period, members, value):
    """Adjust income that already includes the family's private pensions."""
    other_income, private_pension, disregarded = part_2_capital_income_components(
        benunit.members, period
    )
    # Councils disregard actual income from Part 2 capital when its
    # total value does not exceed £10,000.
    return where(
        value > 10_000,
        benunit.sum((other_income - disregarded) * members),
        -benunit.sum(private_pension * members),
    )


def part_2_private_pension_disregard(benunit, period, members, applies, value):
    """Return the pension share each person loses under the £10,000 rule."""
    _, private_pension, _ = part_2_capital_income_components(benunit.members, period)
    family_disregards_income = benunit.project(applies & (value <= 10_000))
    return where(members & family_disregards_income, private_pension, 0)


def pension_credit_supplies_capital(benunit, period):
    """Whether Pension Credit passports capital or supplies its assessment."""
    return benunit("in_receipt_of_guarantee_credit", period) | benunit(
        "in_receipt_of_savings_credit_only", period
    )
