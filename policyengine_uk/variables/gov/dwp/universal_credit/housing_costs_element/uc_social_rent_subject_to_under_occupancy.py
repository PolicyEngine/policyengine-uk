from policyengine_uk.model_api import *


class uc_social_rent_subject_to_under_occupancy(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    label = "Social rent subject to Universal Credit under-occupancy rules"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/36",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/34",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/35",
    )

    def formula_2013(benunit, period, parameters):
        tenure = benunit("benunit_tenure_type", period)
        social = (tenure == tenure.possible_values.RENT_FROM_COUNCIL) | (
            tenure == tenure.possible_values.RENT_FROM_HA
        )
        return (
            social
            & (benunit("uc_eligible_rent", period) > 0)
            & (benunit("uc_social_rent_listed_payer_share", period) == 1)
            & ~benunit("uc_social_rent_under_occupancy_exempt", period)
        )
