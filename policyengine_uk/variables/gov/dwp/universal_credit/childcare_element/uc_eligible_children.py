from policyengine_uk.model_api import *


class uc_childcare_element_eligible_children(Variable):
    value_type = int
    entity = BenUnit
    label = "Universal Credit childcare element eligible children"
    documentation = (
        "Number of eligible children at the start of the year. The monthly "
        "childcare maximum reassesses this count from September."
    )
    definition_period = YEAR

    def formula(benunit, period, parameters):
        person = benunit.members
        eligible_child = person("uc_individual_child_element", period) > 0
        # A pupil may still get the child element after childcare ends.
        ended = person("is_before_first_september_following_16th_birthday", period) & (
            person("uc_pre_september_periods", period) == 0
        )
        return benunit.sum(eligible_child & ~ended)
