from policyengine_uk.model_api import *
from policyengine_uk.utils.healthy_start import mother_index, sum_at_recipient


class healthy_start_entitlement(Variable):
    label = "Healthy Start food entitlement"
    documentation = "Annualised value of each beneficiary's Healthy Start food awards."
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/regulation/8",
        "https://www.legislation.gov.uk/nisr/2006/478/regulation/10",
    )

    def formula_2015(person, period, parameters):
        p = parameters(period).gov.dwp.healthy_start
        child = person("age", period) < p.child_age_limit
        pregnancy = (
            ~child * person("healthy_start_basic_weeks", period) * p.pregnancy_rate
        )
        maternal = person("healthy_start_maternal_weeks_for_child", period)
        stays_with_mother = person(
            "healthy_start_mother_has_parental_responsibility", period
        )
        maternal_value = maternal * stays_with_mother * (p.infant_rate - p.child_rate)
        mother = mother_index(person, period)
        return (
            pregnancy
            + person("healthy_start_child_entitlement", period)
            + sum_at_recipient(person, max_(mother, 0), maternal_value)
        )
