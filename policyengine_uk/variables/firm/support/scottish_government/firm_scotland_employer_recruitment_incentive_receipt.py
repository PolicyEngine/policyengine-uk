from policyengine_uk.model_api import *


class firm_scotland_employer_recruitment_incentive_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Employer recruitment incentives received (Scotland)"
    documentation = (
        "An amount supplied, not a computed rule: No One Left Behind "
        "employer recruitment incentives the firm received in the year from "
        "Scottish councils. Each council sets and approves its own "
        "incentive, so the firm supplies the amount. Exchequer support: a "
        "term of firm_exchequer_support_received. It is not netted off any "
        "tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.edinburgh.gov.uk/employerincentive"
