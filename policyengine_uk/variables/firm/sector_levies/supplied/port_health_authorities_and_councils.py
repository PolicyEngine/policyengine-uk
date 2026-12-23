from policyengine_uk.model_api import *


class firm_port_health_import_check_charges_paid(Variable):
    value_type = float
    entity = Firm
    label = "Port health charges on imported animal products and high-risk food"
    documentation = (
        "An amount supplied by the firm, not a computed rule: official "
        "control charges each port health authority or council sets for "
        "checks on imported products of animal origin and high-risk food at "
        "its border control post (for example Felixstowe 2026-27: £65.43 up "
        "to 6 tonnes plus £10.87 a tonne, at most £497.62). The Defra "
        "common user charge at Dover and Eurotunnel is a separate row; ship "
        "charges are in firm_port_health_ship_charges_paid. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.scpha.gov.uk/fees/"
