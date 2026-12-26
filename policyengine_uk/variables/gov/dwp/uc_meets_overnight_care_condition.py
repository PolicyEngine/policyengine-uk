from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class uc_meets_overnight_care_condition(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Universal Credit overnight care condition"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12"

    def formula(person, period, parameters):
        # Keep the common test (including any explicit override) for HB.
        name = "meets_lha_overnight_care_condition"
        common = person(name, period)
        if is_supplied_input(person, name, period, common):
            return common
        return common | (
            person("has_non_resident_overnight_carer", period)
            & person("uc_has_middle_or_higher_cdp_care_award", period)
        )
