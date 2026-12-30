from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_september import september_amount


class uc_individual_disabled_child_element(Variable):
    value_type = float
    entity = Person
    label = "Universal Credit disabled child element"
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/24/2"

    def formula(person, period, parameters):
        split = september_amount(person, period, "uc_individual_disabled_child_element")
        if split is not None:
            return split
        p = parameters(period).gov.dwp.universal_credit.elements.child.disabled
        child = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        ) & ~person("is_uc_claimant", period)
        higher_condition = person("meets_uc_higher_disabled_child_condition", period)
        disabled = (
            person("is_disabled_for_benefits", period)
            | (person("child_disability_payment", period) > 0)
            | (person("adult_disability_payment", period) > 0)
        )
        return (child & disabled & ~higher_condition) * p.amount * MONTHS_IN_YEAR
