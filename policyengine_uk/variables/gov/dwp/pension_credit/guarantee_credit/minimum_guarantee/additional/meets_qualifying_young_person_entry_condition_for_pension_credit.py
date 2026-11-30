from policyengine_uk.model_api import *


class meets_qualifying_young_person_entry_condition_for_pension_credit(Variable):
    value_type = bool
    entity = Person
    label = "Meets qualifying young person entry condition for Pension Credit"
    documentation = (
        "The entry condition holds automatically under age 19. At 19 the "
        "person must have started, enrolled on or been accepted for their "
        "education or training before their 19th birthday. The separate age "
        "condition limits qualifying young people to ages 16 to 19."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/regulation/4A"

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.pension_credit.guarantee_credit.child.eligibility
        age = person("age", period)
        entry_age = person(
            "age_started_or_accepted_current_education_or_training", period
        )
        return (age < p.education_or_training_start_age_limit) | (
            entry_age < p.education_or_training_start_age_limit
        )
