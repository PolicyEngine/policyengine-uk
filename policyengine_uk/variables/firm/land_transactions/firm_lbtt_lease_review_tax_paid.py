from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_lbtt_lease_review_tax_paid(Variable):
    value_type = float
    entity = Firm
    label = "LBTT already paid on the rent of the firm's Scottish leases reviewed in the year"
    documentation = (
        "The Land and Buildings Transaction Tax already paid on the rent of "
        "the leases in firm_lbtt_lease_review_npv, on the first return and "
        "earlier further returns. The further return pays the tax now due "
        "less this, and an overpayment is repaid (Land and Buildings "
        "Transaction Tax (Scotland) Act 2013 Sch 19 paras 10 and 11). "
        "Defaults to 0; negative values count as 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/10",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/11",
    )
