from policyengine_uk.model_api import *


class has_enhanced_adp_daily_living_award(Variable):
    label = "Enhanced Adult Disability Payment daily living award"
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
        return (amount > 0) & (amount >= (rate - tolerance) * WEEKS_IN_YEAR)
