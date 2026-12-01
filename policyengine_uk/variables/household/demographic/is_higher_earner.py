from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import person_id_rank


class is_higher_earner(Variable):
    value_type = bool
    entity = Person
    label = "Whether this person is the highest earner in a family"
    definition_period = YEAR
    documentation = (
        "Selects the highest adjusted net income in the benefit unit. "
        "Breaks ties by greater age and then by lowest person ID."
    )

    def formula(person, period, parameters):
        income = person("adjusted_net_income", period)
        highest_income = income == person.benunit.max(income)
        age = person("age", period)
        oldest_earner = highest_income & (
            age == person.benunit.max(where(highest_income, age, -np.inf))
        )
        return (
            person.get_rank(
                person.benunit, person_id_rank(person.ids), condition=oldest_earner
            )
            == 0
        )
