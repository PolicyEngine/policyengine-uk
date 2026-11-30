from policyengine_uk.model_api import *


class HousingBenefitChildcareWorkInterruption(Enum):
    NONE = "No interruption"
    SICKNESS_WITH_QUALIFYING_PAYMENT_OR_CREDIT = (
        "Sickness with a specified payment or credit"
    )
    LISTED_PARENTAL_LEAVE_WITH_PAY_ENTITLEMENT = (
        "Listed parental leave with a specified pay entitlement"
    )
    OTHER_ABSENCE = "Other absence excluded from remunerative work"


class housing_benefit_childcare_work_interruption(Variable):
    value_type = Enum
    entity = Person
    definition_period = YEAR
    label = "Housing Benefit childcare work interruption"
    documentation = (
        "Type of current absence from paid work. Sickness with a qualifying payment "
        "or earnings credit covers the sources in paragraph (2). Listed parental leave "
        "covers the kinds of statutory leave in the applicable regulation, with a pay "
        "entitlement under its parental leave provision. Use other absence for unpaid "
        "or other absences that the ordinary remunerative work rule excludes."
    )
    possible_values = HousingBenefitChildcareWorkInterruption
    default_value = HousingBenefitChildcareWorkInterruption.NONE
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )
