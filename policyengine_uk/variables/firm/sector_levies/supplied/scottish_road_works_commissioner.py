from policyengine_uk.model_api import *


class firm_srwr_prescribed_fee_paid(Variable):
    value_type = float
    entity = Firm
    label = "Scottish Road Works Register prescribed fee"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the "
        "prescribed fee the firm paid as an undertaker towards the Scottish "
        "Road Works Register: its share of notices entered in the previous "
        "calendar year (N/TN) times 65% of £1,192,625 less the year's "
        "prescribed amounts (SSI 2026/52 reg 3(6)). The total of prescribed "
        "amounts and the all-undertaker notice count are not published, so "
        "the share cannot be computed. A term of firm_statutory_fees "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2026/52/made"
