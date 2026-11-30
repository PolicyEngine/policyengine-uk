from policyengine_uk.model_api import *


class is_higher_earner(Variable):
    value_type = bool
    entity = Person
    label = "Claimant or partner with the highest adjusted net income"
    documentation = (
        "Selects the benefit unit claimant or their partner with the higher "
        "adjusted net income. A lone claimant is selected."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        income = person("adjusted_net_income", period)
        age = person("age", period)
        tie_breaker = age * 1e-6
        eligible = person("is_claimant_or_partner", period)
        return (
            person.get_rank(person.benunit, -income - tie_breaker, condition=eligible)
            == 0
        )
