from policyengine_uk.model_api import *


class firm_adult_social_care_training_fund_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Adult social care learning and development fund received"
    documentation = (
        "An amount supplied, not a computed rule: reimbursement the firm "
        "received in the year from the Adult Social Care Learning and "
        "Development Support Scheme (England), paid by the NHS Business "
        "Services Authority for the Department of Health and Social Care, "
        "for eligible courses and qualifications. The determinations for "
        "2025-26 and 2026-27 cap payments at £400,000 per employer group "
        "and £25,000 per recipient for Oliver McGowan training, and each "
        "course at a listed maximum (for example £1,540 for the Level 2 "
        "certificate). The caps apply per group and grant year, so they are "
        "not coded. None is published for 2027-28. For a local authority "
        "the receipt is funding within government. Exchequer support: a "
        "term of firm_exchequer_support_received. It is not netted off any "
        "tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/adult-social-care-learning-and-development-support-scheme-grant-determination-2026-to-2027/adult-social-care-learning-and-development-support-scheme-grant-determination-2026-to-2027"
