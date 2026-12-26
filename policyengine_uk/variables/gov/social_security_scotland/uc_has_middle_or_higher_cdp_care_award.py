from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.household.demographic.country import Country


class uc_has_middle_or_higher_cdp_care_award(Variable):
    label = "Middle or higher CDP care award for UC overnight care and renter exemption"
    documentation = (
        "The annual amount test applies throughout the UK. In Scotland these "
        "two UC housing conditions also count 26 weeks at the current year's "
        "entered rate less the weekly tolerance. The annual approximation "
        "counts a half-year tie as qualifying. A missing or NONE Scottish "
        "category falls back to the same person's current DLA care category."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/15",
    )
    entity = Person
    definition_period = YEAR
    value_type = bool

    def formula(person, period, parameters):
        annual = person("has_middle_or_higher_cdp_care_award", period)
        p = parameters(period).gov
        cdp = p.social_security_scotland.child_disability_payment
        if not cdp.in_effect:
            return annual

        scottish = person.household("country", period) == Country.SCOTLAND
        amount = person("cdp_care", period)
        category = person("cdp_care_category", period)
        legacy = person("dla_sc_category", period)
        # Ignore carried-forward inputs. Within the year, select the rate
        # separately for each person, including default NONE entries.
        current = is_supplied_input(person, "cdp_care_category", period, category)
        legacy_current = is_supplied_input(person, "dla_sc_category", period, legacy)
        c = category.possible_values
        use_cdp = current & (category != c.NONE)
        middle = where(
            use_cdp, category == c.MIDDLE, legacy_current & (legacy == c.MIDDLE)
        )
        higher = where(
            use_cdp, category == c.HIGHER, legacy_current & (legacy == c.HIGHER)
        )
        rate = where(higher, cdp.care.higher, cdp.care.middle)
        tolerance = p.dwp.disability_premia.top_rate_amount_tolerance
        threshold = whole_pence((rate - tolerance) * WEEKS_IN_YEAR / 2)
        return annual | (
            scottish
            & (amount > 0)
            & (middle | higher)
            & (whole_pence(amount) >= threshold)
        )
