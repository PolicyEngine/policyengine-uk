from policyengine_uk.model_api import *


class healthy_start_entitlement(Variable):
    label = "Healthy Start food entitlement"
    documentation = (
        "Annual value attributable to the eligible child or pregnant person."
    )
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
        age = person("age", period)
        weekly_rate = select(
            [age < p.infant_age_limit, age < p.child_age_limit],
            [p.infant_rate, p.child_rate],
            p.pregnancy_rate,
        )
        return weekly_rate * person("healthy_start_qualifying_weeks", period)
