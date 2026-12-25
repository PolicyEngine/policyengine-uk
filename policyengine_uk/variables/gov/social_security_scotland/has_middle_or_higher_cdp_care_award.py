from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_by, supplied_input_periods

# The model gives one answer for the year. An award paid for at least half of it
# is nearer to one for the whole year than to none.
SHARE_OF_YEAR = 0.5


def latest_entry(person, variable, period):
    """The start of the latest period, up to this one, with an entry."""
    return max(
        (
            entered.start
            for entered in supplied_input_periods(person, variable)
            if entered.start <= period.start
        ),
        default=None,
    )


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
        "entered. A category from an earlier year than the amount says nothing "
        "about it. Conditions for sums of money read "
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
        amount_entry = latest_entry(person, "cdp_care", period)
        category_entry = latest_entry(person, variable, period)
        if (
            amount_entry is None
            or category_entry is None
            or category_entry < amount_entry
        ):
            return full_year
        category = person(variable, period)
        c = category.possible_values
        rate = select(
            [category == c.HIGHER, category == c.MIDDLE],
            [care.higher, care.middle],
            default=np.inf,
        )
        part_year = amount >= (rate - tolerance) * WEEKS_IN_YEAR * SHARE_OF_YEAR
        return full_year | ((amount > 0) & part_year)
