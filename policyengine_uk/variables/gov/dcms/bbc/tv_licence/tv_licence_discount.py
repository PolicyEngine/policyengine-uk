from policyengine_uk.model_api import *


class tv_licence_discount(Variable):
    label = "TV licence discount"
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/21/section/365A",
        "https://www.gov.uk/government/news/bbc-and-governments-joint-statement-on-delaying-the-tv-licence-fee-for-over-75s",
        "https://www.gov.uk/free-discount-tv-licence",
        "https://www.legislation.gov.uk/uksi/2004/692/regulation/5",
    )

    def formula(household, period, parameters):
        person = household.members
        tv_licence = parameters(period).gov.dcms.bbc.tv_licence
        free_licence_share = household(
            "tv_licence_free_licence_share",
            period,
        )

        # Blind discount. SI 2004/692 reg 5(4): it does not apply to the
        # residential care licence.
        is_blind = person("is_blind", period)
        has_blind = household.any(is_blind)
        in_residential_care = household(
            "lives_in_tv_licence_residential_care_accommodation", period
        )
        blind_discount = (
            has_blind * ~in_residential_care * tv_licence.discount.blind.discount
        )

        return free_licence_share + (1 - free_licence_share) * blind_discount
