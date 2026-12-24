from policyengine_uk.model_api import max_, min_, where
from policyengine_uk.utils.capital_valuation import exact_amount, exact_total
from policyengine_uk.utils.single_precision import exact_pence

PART_2_CAPITAL_SCHEDULES = (
    "https://www.legislation.gov.uk/uksi/2002/1792/schedule/V/part/II",
    "https://www.legislation.gov.uk/uksi/2006/214/schedule/6/part/2",
    "https://www.legislation.gov.uk/uksi/2012/2885/schedule/6/part/2",
    "https://www.legislation.gov.uk/wsi/2013/3029/schedule/5/part/2",
    "https://www.legislation.gov.uk/ssi/2012/319/schedule/4/part/2",
)


# Match trust and settlement income before ordinary interest. The order is
# a convention for aggregate reports, independent of any reformed income list.
PART_2_OTHER_SOURCES = (
    "other_investment_income",
    "miscellaneous_income",
    "property_income",
    "savings_interest_income",
    "dividend_income",
)


def part_2_capital_income_components(
    person, period, *, council_disregard=None, use_pc_fallback=True
):
    """Match the gross tag to its sources once, before any means test filters them."""
    income = max_(0, person("part_2_capital_income", period))
    if not income.any():
        return {}, income, income

    pension_tag = min_(
        income, max_(0, person("part_2_capital_income_in_private_pension", period))
    )
    pension = min_(pension_tag, max_(0, person("private_pension_income", period)))
    # Keep the balance in pence so a fully matched source cannot leave a
    # fraction of a penny of ordinary income at an award threshold.
    remaining = exact_pence(income) - exact_pence(pension_tag)
    matched = {}
    source_tag = person("part_2_capital_income_source", period)
    sources = source_tag.possible_values
    for source in PART_2_OTHER_SOURCES:
        eligible = (source_tag == sources.UNSPECIFIED) | (
            source_tag == sources[source.upper()]
        )
        amount = min_(remaining, max_(0, exact_pence(person(source, period))))
        used = where(eligible, amount, 0)
        remaining -= used
        matched[source] = (used / 100).astype(income.dtype)

    disregard = person("part_2_capital_income_disregarded", period)
    if council_disregard is not None:
        reported = person(council_disregard, period)
        disregard = where(
            person(f"{council_disregard}_supplied", period),
            reported,
            where(use_pc_fallback, disregard, 0),
        )
    return matched, pension, min_(max_(0, disregard), sum(matched.values()) + pension)


def part_2_capital_total(benunit, period, members, *, wales=None):
    """Sum the Part 2 values of the people the claim covers."""
    person = benunit.members
    values = max_(0, exact_amount(person("part_2_capital_value", period)))
    total = benunit.sum(values * members)
    if wales is not None:
        total += where(wales, equitable_life_capital_total(benunit, period, members), 0)
    return exact_total(total)


def equitable_life_capital_total(benunit, period, members):
    """Sum retained Equitable Life payments for the people the claim covers."""
    payments = benunit.members("equitable_life_payment_capital", period)
    return benunit.sum(max_(0, exact_amount(payments)) * members)


def allocate_part_2_disregard(matched, disregard):
    """Apply the capped payment disregard in matching order, then to pensions."""
    counted = {}
    for source, amount in matched.items():
        used = min_(amount, disregard)
        counted[source] = amount - used
        disregard = disregard - used
    return counted, disregard


def council_part_2_income(
    benunit, period, members, applies, value, council_disregard, *, use_pc_fallback=True
):
    """Return retained receipts and exclusions from pension and miscellaneous income."""
    matched, pension, disregard = part_2_capital_income_components(
        benunit.members,
        period,
        council_disregard=council_disregard,
        use_pc_fallback=use_pc_fallback,
    )
    if not matched:
        return {}, pension, pension
    covered = members & benunit.project(applies)
    above_threshold = benunit.project(value > 10_000)
    retained, pension_disregard = allocate_part_2_disregard(matched, disregard)
    counted = {
        name: where(covered & above_threshold, amount, 0)
        for name, amount in retained.items()
    }
    excluded_pension = where(
        covered, where(above_threshold, pension_disregard, pension), 0
    )
    # The ordinary income calculation already leaves out all matched
    # miscellaneous receipts. Only the retained share is added back.
    excluded_misc = matched["miscellaneous_income"] - counted["miscellaneous_income"]
    return counted, excluded_pension, excluded_misc


def ctr_part_2_income(benunit, period):
    """Use the same applicant, partner and Welsh capital test for CTR and its tax."""
    person = benunit.members
    income = max_(0, person("part_2_capital_income", period))
    if not income.any():
        return {}, income
    members = person("is_council_tax_reduction_applicant_or_partner", period)
    country = benunit.household("country", period)
    Country = country.possible_values
    in_gb = (
        (country == Country.ENGLAND)
        | (country == Country.WALES)
        | (country == Country.SCOTLAND)
    )
    counted, pension_disregard, _ = council_part_2_income(
        benunit,
        period,
        members,
        benunit("council_tax_reduction_pensioner", period) & in_gb,
        part_2_capital_total(benunit, period, members, wales=country == Country.WALES),
        "part_2_capital_income_disregarded_for_council_tax_reduction",
    )
    return counted, pension_disregard


def pension_credit_supplies_capital(benunit, period):
    """Whether Pension Credit passports capital or supplies its assessment."""
    return benunit("in_receipt_of_guarantee_credit", period) | benunit(
        "in_receipt_of_savings_credit_only", period
    )
