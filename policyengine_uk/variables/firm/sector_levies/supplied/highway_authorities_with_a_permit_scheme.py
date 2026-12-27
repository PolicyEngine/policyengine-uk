from policyengine_uk.model_api import *


class firm_street_works_permit_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Street works permit fees (England)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the permit "
        "fees the firm pays to highway authorities running a street works "
        "permit scheme in England, at each scheme's rates within the legal "
        "maxima (£240 a permit, £105 a provisional advance authorisation, "
        "£45 a variation). A term of firm_statutory_fees through the fee "
        "table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2007/3372/regulation/30"
