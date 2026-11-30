from policyengine_uk.model_api import *


class HousingBenefitChildcareExpenseCategory(Enum):
    UNSPECIFIED = "Unclassified childcare in existing inputs"
    GB_REGISTERED_OR_EXEMPT = (
        "Registered or exempt provider under the listed GB legislation"
    )
    TAX_CREDIT_PROVIDER = "Approved or prescribed tax credit childcare provider"
    FOSTER_PARENT = "Foster parent caring for a child they do not foster"
    GB_KINSHIP_CARER = "Kinship carer in Great Britain caring for a different child"
    DOMICILIARY_CARE = "Domiciliary care under the applicable regulations"
    NON_RELATIVE_AT_HOME = "Non-relative caring wholly or mainly in the child’s home"
    OTHER = "Other provider"


class housing_benefit_childcare_expense_category(Variable):
    value_type = Enum
    entity = Person
    definition_period = YEAR
    label = "Housing Benefit childcare provider category"
    documentation = (
        "Provider of the ordinary childcare expenses recorded on the child, after "
        "removing the separately reported education, partner, relative and school-only "
        "portions. Choose the provider’s legal registration or factual care category. "
        "Unspecified retains the assumption for unclassified childcare expenses."
    )
    possible_values = HousingBenefitChildcareExpenseCategory
    default_value = HousingBenefitChildcareExpenseCategory.UNSPECIFIED
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )
