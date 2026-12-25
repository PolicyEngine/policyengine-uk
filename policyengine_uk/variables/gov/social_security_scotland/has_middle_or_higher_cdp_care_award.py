from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_by

# The model gives one answer for the year. An award paid for at least half of it
# is nearer to one for the whole year than to none.
SHARE_OF_YEAR = 0.5


class has_middle_or_higher_cdp_care_award(Variable):
    label = "Middle or higher Child Disability Payment care award"
    documentation = (
        "Whether the person is paid the care component of Child Disability "
        "Payment at the middle or highest rate. An amount (cdp_care) that "
        "reaches 52 × (the middle weekly rate less the weekly tolerance) "
        "counts, whatever the category. An amount for part of the year counts "
        "if the entered category is MIDDLE or HIGHER and the amount reaches 26 "
        "weeks at that category's rate, less the tolerance: the conditions "
        "that read this hold while the award is paid, and the model gives one "
        "answer for the year. The category is the one that cdp_care reads: "
        "cdp_care_category, or dla_sc_category where no Scottish category is "
        "entered. It must be entered for the same year: an earlier year's "
        "category says nothing about this year's amount. Conditions for sums of money read "
        "has_highest_cdp_care_award, which tests the amount alone."
    )
    reference = "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12"
    entity = Person
    definition_period = YEAR
    value_type = bool

    def formula(person, period, parameters):
        p = parameters(period).gov
        if not p.social_security_scotland.child_disability_payment.in_effect:
            return person.empty_array()
        amount = person("cdp_care", period)
        care = p.social_security_scotland.child_disability_payment.care
        tolerance = p.dwp.disability_premia.top_rate_amount_tolerance
        full_year = (amount > 0) & (amount >= (care.middle - tolerance) * WEEKS_IN_YEAR)

        variable = "cdp_care_category"
        if not supplied_by(person, variable, period):
            variable = "dla_sc_category"
        category = person(variable, period)
        # An earlier year's category carries forward, but an amount doesn't:
        # cdp_care works out a full year where none is entered.
        if not is_supplied_input(person, variable, period, category):
            return full_year
        c = category.possible_values
        rate = select(
            [category == c.HIGHER, category == c.MIDDLE],
            [care.higher, care.middle],
            default=np.inf,
        )
        part_year = amount >= (rate - tolerance) * WEEKS_IN_YEAR * SHARE_OF_YEAR
        return full_year | ((amount > 0) & part_year)
