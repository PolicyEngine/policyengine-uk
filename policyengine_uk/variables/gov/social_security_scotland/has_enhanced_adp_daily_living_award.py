from policyengine_uk.model_api import *


class has_enhanced_adp_daily_living_award(Variable):
    label = "Enhanced Adult Disability Payment daily living award"
    documentation = (
        "The model counts an award of the Adult Disability Payment daily living "
        "component at the enhanced rate when the year's "
        "amount (adp_daily_living) reaches 52 × (enhanced weekly rate − weekly "
        "tolerance), with the tolerance in "
        "gov.dwp.disability_premia.top_rate_amount_tolerance. The amount "
        "follows from the category, at 52 weeks, unless an amount is entered. "
        "An entered amount decides the rate even when adp_daily_living_category "
        "is entered too, so the amount for an award that ran for only part of "
        "the year can miss the rate."
    )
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
