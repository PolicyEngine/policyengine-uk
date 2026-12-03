from policyengine_uk.model_api import *


class uc_liable_for_qualifying_household_rent(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Liable for qualifying Universal Credit rent shared by the household"
    documentation = (
        "The model identifies payers of the same ordinary rent for the "
        "household’s accommodation using is_liable_for_household_rent and "
        "checks that their benefit unit has qualifying ordinary rent. "
        "Supply the person-level liability facts for a common rent payment "
        "where the inferred household roles differ from the liable payers."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/34",
    )

    def formula(person, period, parameters):
        return person("is_liable_for_household_rent", period) & (
            person.benunit("uc_qualifying_ordinary_rent", period) > 0
        )
