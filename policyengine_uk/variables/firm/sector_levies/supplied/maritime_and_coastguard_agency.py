from policyengine_uk.model_api import *


class firm_mca_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "MCA fixed fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Maritime and "
        "Coastguard Agency fees other than the surveyor hourly rate row of "
        "gov.fees.maritime_and_coastguard_agency: the fixed fees for "
        "registration, certification and other services in the Schedule to "
        "the Merchant Shipping (Fees) Regulations 2018. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2018/1104"
