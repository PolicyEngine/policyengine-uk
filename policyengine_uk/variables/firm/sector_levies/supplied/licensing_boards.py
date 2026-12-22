from policyengine_uk.model_api import *


class firm_scottish_alcohol_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Scottish alcohol premises licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the premises "
        "licence application and annual fees the firm paid Scottish "
        "licensing boards under the Licensing (Scotland) Act 2005. Each "
        "board sets its fee up to a national maximum by rateable value "
        "category (SSI 2007/553 regs 4-8: application up to £200 to £2,000, "
        "annual fee up to £180 to £900). A term of firm_statutory_fees "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2007/553/regulation/8"
