from policyengine_uk.model_api import *


class has_highest_cdp_care_award(Variable):
    label = "Highest Child Disability Payment care award"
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
        return (amount > 0) & (amount >= (rate - tolerance) * WEEKS_IN_YEAR)
