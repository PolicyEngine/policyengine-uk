from policyengine_uk.model_api import *


class firm_pharmacy_other_nhs_income(Variable):
    value_type = float
    entity = Firm
    label = "Other NHS community pharmacy income"
    documentation = (
        "An amount supplied, not a computed rule: NHS income the firm "
        "received in the year as a community pharmacy in England other than "
        "the fees counted in the other pharmacy inputs: drug cost "
        "reimbursement, medicine margin, independent prescribing fees and "
        "other services. It holds England income only: Scotland, Wales and "
        "Northern Ireland pharmacy income is in "
        "firm_scotland_community_pharmacy_income, "
        "firm_wales_community_pharmacy_income and "
        "firm_ni_community_pharmacy_income. Exclude the foundation trainee pharmacist grant, which is in "
        "firm_foundation_trainee_pharmacist_grant_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/community-pharmacy-contractual-framework-financial-year-2026-to-2027/community-pharmacy-contractual-framework-financial-year-2026-to-2027"
