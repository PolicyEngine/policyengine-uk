from policyengine_uk.model_api import *


class firm_renewables_obligation_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Renewables Obligation certificate income received by the firm (GB)"
    documentation = (
        "An amount supplied, not a computed rule: what the firm received in "
        "the year for Renewables Obligation Certificates (ROCs) issued for "
        "its renewable generation in Great Britain, from sales to suppliers "
        "and its share of the redistributed buy-out fund. Suppliers buy ROCs "
        "or pay the buy-out price and pass the cost into electricity bills, "
        "so this is levy-funded support (classed by the scheme's form even "
        "where it overlaps public funds). It is supplied rather than "
        "computed because ROC prices are negotiated between generator and "
        "supplier; the buy-out price only bounds them, and technology bands "
        "are not machine-readable. Northern Ireland ROCs are separate. "
        "Defaults to 0. It is not netted off any tax."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.ofgem.gov.uk/data/renewables-obligation-buy-out-price-and-mutualisation-threshold-and-ceilings-2026-2027"
