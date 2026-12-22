from policyengine_uk.model_api import *


class firm_canal_river_trust_business_licence_paid(Variable):
    value_type = float
    entity = Firm
    label = "Canal & River Trust business boat licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the yearly "
        "business boat licence fees the firm pays the Canal & River Trust, "
        "by licence type and boat length (published only through the "
        "Trust's online calculator). A term of firm_statutory_fees through "
        "the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://licensing.canalrivertrust.org.uk/BusinessLicencePrices"
