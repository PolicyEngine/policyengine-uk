from policyengine_uk.model_api import *


class has_enhanced_adp_daily_living_award(Variable):
    label = "Enhanced Adult Disability Payment daily living award"
    documentation = (
        "A positive adp_daily_living amount qualifies if "
        "adp_daily_living_category is ENHANCED, even for part of a year. "
        "An amount reaching 52 × (the enhanced weekly rate less the "
        "weekly tolerance) also qualifies, even with a lower or missing category."
    )
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/24"
    entity = Person
    definition_period = YEAR
    value_type = bool

    def formula(person, period, parameters):
        p = parameters(period).gov
        if not p.social_security_scotland.adult_disability_payment.in_effect:
            return person.empty_array()
        amount = person("adp_daily_living", period)
        rate = p.social_security_scotland.adult_disability_payment.daily_living.enhanced
        tolerance = p.dwp.disability_premia.top_rate_amount_tolerance
        category = person("adp_daily_living_category", period)
        qualifying_category = category == category.possible_values.ENHANCED
        threshold = (rate - tolerance) * WEEKS_IN_YEAR
        return (amount > 0) & (qualifying_category | (amount >= threshold))
