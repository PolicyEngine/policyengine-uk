from policyengine_uk.model_api import *


class has_highest_cdp_care_award(Variable):
    label = "Highest Child Disability Payment care award"
    documentation = (
        "A positive cdp_care amount qualifies if "
        "cdp_care_category is HIGHER, even for part of a year. "
        "An amount reaching 52 × (the highest weekly rate less the "
        "weekly tolerance) also qualifies, even with a lower or missing category."
    )
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/24"
    entity = Person
    definition_period = YEAR
    value_type = bool

    def formula(person, period, parameters):
        p = parameters(period).gov
        if not p.social_security_scotland.child_disability_payment.in_effect:
            return person.empty_array()
        amount = person("cdp_care", period)
        rate = p.social_security_scotland.child_disability_payment.care.higher
        tolerance = p.dwp.disability_premia.top_rate_amount_tolerance
        category = person("cdp_care_category", period)
        qualifying_category = category == category.possible_values.HIGHER
        threshold = (rate - tolerance) * WEEKS_IN_YEAR
        return (amount > 0) & (qualifying_category | (amount >= threshold))
