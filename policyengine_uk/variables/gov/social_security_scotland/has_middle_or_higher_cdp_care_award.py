from policyengine_uk.model_api import *


class has_middle_or_higher_cdp_care_award(Variable):
    label = "Middle or higher Child Disability Payment care award"
    documentation = (
        "The model counts an award of the Child Disability Payment care "
        "component at the middle or highest rate when the year's "
        "amount (cdp_care) reaches 52 × (middle weekly rate − weekly "
        "tolerance), with the tolerance in "
        "gov.dwp.disability_premia.top_rate_amount_tolerance. The amount "
        "follows from the category, at 52 weeks, unless an amount is entered. "
        "An entered amount decides the rate even when cdp_care_category "
        "is entered too, so the amount for an award that ran for only part of "
        "the year can miss the rate."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool

    def formula(person, period, parameters):
        p = parameters(period).gov
        if not p.social_security_scotland.child_disability_payment.in_effect:
            return person.empty_array()
        amount = person("cdp_care", period)
        rate = p.social_security_scotland.child_disability_payment.care.middle
        tolerance = p.dwp.disability_premia.top_rate_amount_tolerance
        return (amount > 0) & (amount >= (rate - tolerance) * WEEKS_IN_YEAR)
