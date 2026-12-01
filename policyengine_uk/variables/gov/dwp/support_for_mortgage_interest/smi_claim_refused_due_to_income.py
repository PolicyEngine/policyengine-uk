from policyengine_uk.model_api import *


class SMIClaimRefusedDueToIncome(Enum):
    NONE = "None"
    PENSION_CREDIT = "Pension Credit"
    INCOME_BASED_JSA = "Income-based Jobseeker’s Allowance"
    INCOME_RELATED_ESA = "Income-related Employment and Support Allowance"
    INCOME_SUPPORT = "Income Support"


class smi_claim_refused_due_to_income(Variable):
    value_type = Enum
    possible_values = SMIClaimRefusedDueToIncome
    default_value = SMIClaimRefusedDueToIncome.NONE
    entity = BenUnit
    definition_period = YEAR
    label = "Benefit claim with a nil award solely due to income"
    documentation = (
        "The benefit the claimant applied for and would receive but for "
        "income at or above the applicable amount. Supply the refusal "
        "only when the claimant meets the other conditions of the benefit. "
        "The model checks whether qualifying loan interest exceeds the excess income."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/2/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/2/2026-04-06",
    )
