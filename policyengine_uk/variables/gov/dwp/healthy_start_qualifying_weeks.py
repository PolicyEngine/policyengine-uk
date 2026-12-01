from policyengine_uk.model_api import *
from policyengine_uk.utils.healthy_start import mother_index


class healthy_start_qualifying_weeks(Variable):
    label = "Qualifying weeks for Healthy Start"
    documentation = (
        "Annualised weeks for which the person qualifies for any Healthy Start "
        "food award. The calculation holds age and family circumstances fixed "
        "at assessment. It uses one twelfth of annual Universal Credit earnings "
        "for the assessment-period test. It accounts for the dates when routes "
        "open and for the income-related ESA closure. Benefit-unit membership "
        "proxies responsibility for qualifying benefits."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = "week"
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/478/regulation/4",
    )

    def formula_2015(person, period, parameters):
        basic = person("healthy_start_basic_weeks", period)
        maternal = person("healthy_start_maternal_weeks_for_child", period)
        if not np.any(maternal):
            return basic
        stays_with_mother = person(
            "healthy_start_mother_has_parental_responsibility", period
        )
        mother = mother_index(person, period)
        maternal_weeks = person.empty_array()
        np.maximum.at(maternal_weeks, max_(mother, 0), maternal * stays_with_mother)
        return max_(basic, max_(maternal_weeks, maternal * ~stays_with_mother))
