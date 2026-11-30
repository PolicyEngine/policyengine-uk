from policyengine_uk.model_api import *


class HousingBenefitChildcarePartnerException(Enum):
    NONE = "No reported exception"
    HOSPITAL_INPATIENT = "Hospital inpatient"
    CUSTODY = "Serving a custodial sentence or remanded in custody"
    INCAPACITY_FACT = "Specified incapacity premium, status, payment or vehicle"


class housing_benefit_childcare_partner_exception(Variable):
    value_type = Enum
    entity = Person
    definition_period = YEAR
    label = "Housing Benefit childcare partner exception"
    documentation = (
        "Hospital or custody status, or a specific statutory incapacity fact "
        "unavailable elsewhere in the model. The incapacity category covers the "
        "applicable premium or ESA group, statutory protection, qualifying "
        "disability payment or suspension, or specified vehicle in paragraph (11). "
        "Use the separate linked duration inputs for paragraph (11)(c) and (ca)."
    )
    possible_values = HousingBenefitChildcarePartnerException
    default_value = HousingBenefitChildcarePartnerException.NONE
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )
