from policyengine_uk.model_api import *


class firm_ofgem_offshore_transmission_tender_paid(Variable):
    value_type = float
    entity = Firm
    label = "Ofgem offshore transmission tender payments"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the payments "
        "the firm made to Ofgem as a developer or bidder in an offshore "
        "transmission tender round, which Ofgem sets for each stage to "
        "recover its tender costs (SI 2015/1555 regs 4-10, 18, 30). There "
        "is no published rate. A term of firm_statutory_fees through the "
        "fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2015/1555/body"
