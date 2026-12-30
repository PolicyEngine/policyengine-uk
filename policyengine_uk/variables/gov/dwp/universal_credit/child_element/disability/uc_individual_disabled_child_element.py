from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_september import september_amount
from policyengine_uk.utils.disability_awards import positive_award


class uc_individual_disabled_child_element(Variable):
    value_type = float
    entity = Person
    label = "Universal Credit disabled child element"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "The lower disabled child addition, for a child or qualifying young "
        "person with an award of disability living allowance, personal "
        "independence payment, Child Disability Payment or Adult Disability "
        "Payment who does not meet the higher condition. The model also "
        "accepts the generic disability input (is_disabled_for_benefits)."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/24",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/25",
    )

    @september_amount("uc_individual_disabled_child_element")
    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.elements.child.disabled
        child = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        ) & ~person("is_uc_claimant", period)
        higher_condition = person("meets_uc_higher_disabled_child_condition", period)
        disabled = person("is_disabled_for_benefits", period)
        for benefit in p.qualifying_benefits:
            disabled = disabled | positive_award(person, period, benefit)
        return (child & disabled & ~higher_condition) * p.amount * MONTHS_IN_YEAR
