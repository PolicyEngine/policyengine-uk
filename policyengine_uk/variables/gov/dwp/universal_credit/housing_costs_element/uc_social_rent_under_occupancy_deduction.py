from policyengine_uk.model_api import *


class uc_social_rent_under_occupancy_deduction(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Universal Credit social rent under-occupancy deduction"
    defined_for = "uc_social_rent_subject_to_under_occupancy"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/1/made",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/36",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/35",
    )

    def formula_2013(benunit, period, parameters):
        # Sample 30 April for early annual periods as for later fiscal years.
        april_end = period.start.offset(3, MONTH).offset("last-of", MONTH)
        rates = parameters(
            april_end
        ).gov.dwp.universal_credit.elements.housing.under_occupancy
        bedrooms = benunit.value_from_first_person(
            benunit.members.household("num_bedrooms", period)
        )
        excess = bedrooms - benunit("LHA_allowed_bedrooms", period)
        rate = where(
            excess >= 2,
            rates.two_or_more_excess_bedrooms,
            where(excess == 1, rates.one_excess_bedroom, 0),
        )
        return benunit("uc_eligible_rent", period) * rate
