from policyengine_uk.model_api import *


class firm_motor_finance_redress_paid(Variable):
    value_type = float
    entity = Firm
    label = "Motor finance redress the firm paid"
    documentation = (
        "An amount supplied, not a computed rule: redress the firm paid "
        "customers in the year for motor finance commission arrangements, "
        "under complaints rules or a lender's own scheme. No settled "
        "scheme formula applies. A term of firm_penalties_and_awards "
        "through the fee table. Supply the redress paid, not a provision. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.fca.org.uk/news/statements/fca-not-defend-motor-finance-scheme-legal-challenges-sets-out-no-scheme-plans"
