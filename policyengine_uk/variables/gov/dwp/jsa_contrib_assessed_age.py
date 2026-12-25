from policyengine_uk.model_api import *


class jsa_contrib_assessed_age(Variable):
    value_type = float
    entity = Person
    label = "Age for an assessed contribution-based Jobseeker's Allowance award"
    documentation = (
        "The person's age for the payable weeks of this year's assessed award, "
        "where it differs from the model's age. A dataset reset, or a "
        "multi-year policyengine-core file, keeps the first year's age in later "
        "years. Zero means that no age was entered, and the award uses the "
        "model's age. An age applies only in the year it is supplied for. It "
        "affects no other benefit."
    )
    definition_period = YEAR
    unit = "year"
    default_value = 0

    def formula(person, period, parameters):
        # An age entered for one year is not the age in the next.
        return person.empty_array()
