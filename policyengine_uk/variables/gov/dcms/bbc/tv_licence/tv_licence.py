from policyengine_uk.model_api import *


class tv_licence(Variable):
    label = "TV licence"
    documentation = (
        "Net cost of a TV licence: the colour licence fee, or the flat "
        "residential care fee for a household with "
        "lives_in_tv_licence_residential_care_accommodation, less "
        "tv_licence_discount."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/21/section/363",
        "https://www.legislation.gov.uk/uksi/2016/704/regulation/9/made",
        "https://www.legislation.gov.uk/uksi/2004/692/schedule/4",
    )
    category = TAX

    def formula(household, period, parameters):
        licence_required = household("tv_licence_required", period)
        discount = household("tv_licence_discount", period)
        would_evade = household("would_evade_tv_licence_fee", period)
        in_residential_care = household(
            "lives_in_tv_licence_residential_care_accommodation", period
        )
        p = parameters(period).gov.dcms.bbc.tv_licence
        fee = where(in_residential_care, p.residential_care, p.colour)
        return (licence_required & ~would_evade) * fee * (1 - discount)
