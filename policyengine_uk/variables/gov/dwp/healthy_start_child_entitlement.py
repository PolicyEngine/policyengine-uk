from policyengine_uk.model_api import *


class healthy_start_child_entitlement(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    label = "Healthy Start award attributable to the child"
    documentation = (
        "Annualised value of the child's own food award and any maternal award "
        "transferred to the child."
    )

    def formula_2015(person, period, parameters):
        p = parameters(period).gov.dwp.healthy_start
        child = person("age", period) < p.child_age_limit
        weeks = person("healthy_start_basic_weeks", period)
        return child * weeks * p.child_rate + (
            ~person("healthy_start_mother_has_parental_responsibility", period)
            * person("healthy_start_maternal_weeks_for_child", period)
            * (p.infant_rate - p.child_rate)
        )
