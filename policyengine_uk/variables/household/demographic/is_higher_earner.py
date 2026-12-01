from policyengine_uk.model_api import *


class is_higher_earner(Variable):
    value_type = bool
    entity = Person
    label = "Claimant or partner with the highest adjusted net income"
    documentation = (
        "Selects the benefit unit claimant or their partner with the higher "
        "adjusted net income. On equal income the benefit unit head takes "
        "priority as the model's claimant. If the head is outside the "
        "claimant and partner mask, the eldest eligible person takes priority."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        income = person("adjusted_net_income", period)
        eligible = person("is_claimant_or_partner", period)
        highest_income = person.benunit.max(where(eligible, income, -inf))
        tied = eligible & (income == highest_income)
        head = tied & person("is_benunit_head", period)
        candidates = where(person.benunit.any(head), head, tied)
        age = person("age", period)
        return person.get_rank(person.benunit, -age, condition=candidates) == 0
