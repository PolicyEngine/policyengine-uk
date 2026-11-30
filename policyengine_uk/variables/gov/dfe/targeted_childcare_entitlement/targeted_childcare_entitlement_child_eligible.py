from policyengine_uk.model_api import *


class targeted_childcare_entitlement_child_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Child meets the targeted childcare qualifying conditions"
    documentation = (
        "Whether a child in England meets a family or child-specific route "
        "to the targeted entitlement. The birthday terms determine when an "
        "eligible child gets funded hours."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2014/2147/regulation/1"

    def formula(person, period, parameters):
        country = person.household("country", period)
        criteria = parameters(period).gov.dfe.targeted_childcare_entitlement
        eligible_family = person.benunit(
            "targeted_childcare_entitlement_eligible", period
        )
        eligible_child = add(person, period, criteria.qualifying_child_criteria) > 0
        return (country == country.possible_values.ENGLAND) & (
            eligible_family | eligible_child
        )
