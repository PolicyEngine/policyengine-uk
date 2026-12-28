from policyengine_uk.model_api import *


class adult_dependants_grant_dependants_income(Variable):
    value_type = float
    entity = Person
    label = "Combined dependant and partner income for Adult Dependants' Grant"
    documentation = (
        "Enter prior-year residual income of the partner and adult dependants plus "
        "dependent children's net income. For care leavers the default approximates "
        "this with other benefit-unit members' current net income and the separately "
        "entered non-partner dependant income."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47/2026-08-01"

    def formula(person, period, parameters):
        family = person.benunit.sum(person.benunit.members("net_income", period))
        other = person("adult_dependants_grant_other_adult_income", period)
        return family - person("net_income", period) + other
