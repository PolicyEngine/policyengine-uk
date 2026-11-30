from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments


RATE_NAMES = ("one_spare_bedroom", "two_or_more_spare_bedrooms")


def is_in_northern_ireland(benunit, period):
    region = benunit.value_from_first_person(
        benunit.members.household("region", period)
    )
    return region == region.possible_values.NORTHERN_IRELAND


def social_sector_renter(benunit, period):
    tenure = benunit("benunit_tenure_type", period)
    types = tenure.possible_values
    social = (tenure == types.RENT_FROM_COUNCIL) | (tenure == types.RENT_FROM_HA)
    return social & ~benunit("is_social_sector_shared_ownership_tenancy", period)


def spare_bedroom_rate(rates, bedrooms, allowed):
    spare = bedrooms - allowed
    return select(
        [spare == 1, spare >= 2],
        [rates.one_spare_bedroom, rates.two_or_more_spare_bedrooms],
        default=0,
    )


def size_criteria_segments(benunit, period, scheme, *extra_rules):
    schedule = benunit.simulation.tax_benefit_system.parameters.gov.dwp.social_sector_size_criteria
    gb = f"{scheme}_applies_in_gb"
    ni = f"{scheme}_applies_in_ni"
    names = (*RATE_NAMES, gb, ni, "sanctuary_scheme_exemption", *extra_rules)
    northern_ireland = is_in_northern_ireland(benunit, period)
    for rates, share in fiscal_year_segments(
        {name: schedule.children[name] for name in names}, period.start.year
    ):
        applies = where(northern_ireland, getattr(rates, ni), getattr(rates, gb))
        yield rates, share, applies
