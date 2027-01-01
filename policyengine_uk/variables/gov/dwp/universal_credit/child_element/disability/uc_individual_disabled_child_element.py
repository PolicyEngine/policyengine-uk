from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_disabled_child import award_shares
from policyengine_uk.utils.uc_september import september_amount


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
        "Payment for periods outside the higher tier. Successive benefits "
        "add up to at most a year. The generic disability input "
        "(is_disabled_for_benefits) supplies a full lower year only when "
        "no paid care, daily living or mobility component has an entered "
        "category and a positive rate from which to estimate duration."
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
        lower, higher = award_shares(person, period, parameters)
        # A direct higher condition without a measured share covers the year.
        full_override = higher_condition & (higher == 0)
        return (child & ~full_override) * p.amount * MONTHS_IN_YEAR * lower
