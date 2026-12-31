from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_work_related_requirements import (
    other_member_of_single_claim,
)


class uc_LCW_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit limited capability for work element"
    documentation = (
        "The lower health element, for a claimant with limited capability for "
        "work who isn't also limited in work-related activity. It ended for "
        "new claims on 3 April 2017, so it is zero from 2017-18. The model "
        "doesn't hold when a claimant's limited capability began, and leaves "
        "out people who had the element before that day and keep it (SI "
        "2017/204 Schedule 2). An award has one health element, the higher "
        "one if either joint claimant qualifies for it (regulation 27(4)). A "
        "claimant who gets the carer element doesn't get this one too "
        "(regulation 29(4)(b)). The model leaves out the three months a new "
        "claimant waits for either element (regulation 28): for those, enter "
        "nil for this element or for uc_LCWRA_element. A claimant who waits "
        "for the higher element doesn't get the lower one instead."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/27/2015-04-15",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/29/2015-04-15",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/36/2015-04-15",
        "https://www.legislation.gov.uk/uksi/2017/204/made",
    )

    def formula(benunit, period, parameters):
        elements = parameters(period).gov.dwp.universal_credit.elements
        amount = elements.limited_capability_for_work.amount
        if amount == 0:
            return benunit.empty_array()
        person = benunit.members
        claimant = person(
            "is_uc_assessed_claimant", period
        ) & ~other_member_of_single_claim(person, period)
        qualifies = (
            claimant
            & person("uc_limited_capability_for_work", period)
            # Regulation 27(1) gives this person the higher element, never the
            # lower one, also while they wait for it (regulation 28).
            & ~person("uc_limited_capability_for_WRA", period)
            & ~person("uc_carer_element_included_for_claimant", period)
        )
        higher_element = benunit("uc_LCWRA_element", period) > 0
        return (benunit.any(qualifies) & ~higher_element) * amount * MONTHS_IN_YEAR
