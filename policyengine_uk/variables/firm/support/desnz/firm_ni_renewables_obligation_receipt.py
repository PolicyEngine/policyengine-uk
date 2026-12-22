from policyengine_uk.model_api import *


class firm_ni_renewables_obligation_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Northern Ireland Renewables Obligation income received by the firm"
    documentation = (
        "An amount supplied, not a computed rule: what the firm received in "
        "the year for Northern Ireland Renewables Obligation Certificates "
        "(NIROCs) issued for its generation in Northern Ireland, from sales "
        "to suppliers and its share of the redistributed buy-out fund. "
        "Suppliers recover the cost from electricity bills, so this is "
        "levy-funded support. The certificates issued per MWh follow the "
        "Department for the Economy's banding levels from 1 July 2015, "
        "grandfathered at accreditation (NIRO closed to new generation in "
        "2017), but the value of a certificate is negotiated between "
        "generator and supplier and no rule fixes it, so the income is "
        "supplied rather than computed. Great Britain certificates are in "
        "firm_renewables_obligation_receipt. Defaults to 0. It is not netted "
        "off any tax."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.economy-ni.gov.uk/sites/default/files/publications/deti/ROC%20-%20MWh%20Banding%20Levels%20from%201%20July%202015.pdf"
