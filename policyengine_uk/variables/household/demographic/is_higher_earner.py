from policyengine_uk.model_api import *


class is_higher_earner(Variable):
    value_type = bool
    entity = Person
    label = "Whether this person is the highest earner in a family"
    definition_period = YEAR

    def formula(person, period, parameters):
        income = person("adjusted_net_income", period)
        highest_income = income == person.benunit.max(income)
        age = person("age", period)
        return person.get_rank(person.benunit, -age, condition=highest_income) == 0
