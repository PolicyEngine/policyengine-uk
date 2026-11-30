from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_work_related_requirements import (
    other_member_of_single_claim,
)


class uc_saved_lcw_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit saved limited capability for work element"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "The award includes one saved limited capability for work element "
        "if a claimant has saved entitlement and receives no carer element "
        "in their own right, and the award includes no LCWRA element."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/27/2017-04-02",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/29/2017-04-02",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/28/made",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/30/made",
    )

    def formula_2017(benunit, period, parameters):
        person = benunit.members
        claimant = person(
            "is_uc_assessed_claimant", period
        ) & ~other_member_of_single_claim(person, period)
        saved_entitlement = claimant & person("uc_has_saved_lcw_entitlement", period)
        carer = person("uc_carer_element_included_for_claimant", period)
        has_lcwra_element = benunit("uc_LCWRA_element", period) > 0
        included = benunit.any(saved_entitlement & ~carer) & ~has_lcwra_element
        amount = parameters(period).gov.dwp.universal_credit.elements.disabled
        return included * amount.saved_lcw_amount * MONTHS_IN_YEAR
