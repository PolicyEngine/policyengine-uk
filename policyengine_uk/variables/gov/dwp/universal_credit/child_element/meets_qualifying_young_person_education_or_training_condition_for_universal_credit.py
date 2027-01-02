from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class meets_qualifying_young_person_education_or_training_condition_for_universal_credit(
    Variable
):
    value_type = bool
    entity = Person
    label = (
        "Meets qualifying young person education or training condition for "
        "Universal Credit"
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/5"

    def formula(person, period, parameters):
        non_advanced = person("is_in_non_advanced_education", period)
        # Only the September reassessment newly depends on education.
        reassessed = person(
            "is_before_first_september_following_16th_birthday", period
        ) & (person("uc_pre_september_periods", period) == 0)
        if reassessed.any():
            name = "is_in_non_advanced_education"
            education = person("current_education", period)
            missing = ~split_amount_rows(person, "current_education", period, education)
            stage = education.possible_values
            studying = missing | (
                (education != stage.NOT_IN_EDUCATION) & (education != stage.TERTIARY)
            )
            if is_supplied_input(person, name, period, non_advanced):
                missing = ~split_amount_rows(person, name, period, non_advanced)
            non_advanced = where(
                reassessed & missing,
                studying & ~person("is_apprentice", period),
                non_advanced,
            )
        return non_advanced | person("is_in_approved_training", period)
