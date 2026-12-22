from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_lbtt_lease_review_npv(Variable):
    value_type = float
    entity = Firm
    label = "Firm recalculated rent net present value on Scottish leases reviewed in the year"
    documentation = (
        "For the firm's chargeable non-residential leases in Scotland that "
        "reach a review date in the year (the third anniversary of the "
        "effective date and each later third anniversary, while the lease "
        "is not assigned or ended), or that are assigned or end in the year, "
        "the total net present value of the rent as worked out for the "
        "further Land and Buildings Transaction Tax return due then: the "
        "actual rent payable to date and the projected rent for the rest of "
        "the term (Revenue Scotland LBTT6007; Land and "
        "Buildings Transaction Tax (Scotland) Act 2013 Sch 19 paras 10 and "
        "11). The tax on it, less firm_lbtt_lease_review_tax_paid, is added "
        "to firm_land_and_buildings_transaction_tax. Defaults to 0; negative "
        "values count as 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/10",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/11",
        "https://revenue.scot/taxes/land-buildings-transaction-tax/lbtt-legislation-guidance/lease-transactions-technical-guidance/lbtt6007-three-yearly-review-tax-chargeable",
    )
