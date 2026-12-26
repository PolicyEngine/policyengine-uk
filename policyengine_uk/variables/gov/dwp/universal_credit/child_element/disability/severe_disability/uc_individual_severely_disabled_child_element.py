from policyengine_uk.model_api import *
from policyengine_uk.utils.assessed_esa_award import partial_esa_weeks


class uc_individual_severely_disabled_child_element(Variable):
    value_type = float
    entity = Person
    label = "Universal Credit severely disabled child element"
    definition_period = YEAR
    unit = GBP
    defined_for = "meets_uc_higher_disabled_child_condition"
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/24/2"

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.elements.child.severely_disabled
        child = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        ) & ~person("is_uc_claimant", period)
        share = 1 - partial_esa_weeks(person, period) / WEEKS_IN_YEAR
        return child * p.amount * MONTHS_IN_YEAR * share
