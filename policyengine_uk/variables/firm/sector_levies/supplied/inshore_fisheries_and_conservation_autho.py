from policyengine_uk.model_api import *


class firm_ifca_permit_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Inshore fishing permit fees (IFCAs)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the permit "
        "fees the firm paid inshore fisheries and conservation authorities "
        "in England for fishing permits under their byelaws (for example "
        "Eastern IFCA's Wash cockle and mussel permits). Each of the ten "
        "IFCAs sets its own fees; there is no national rate or cap. A term "
        "of firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.eastern-ifca.gov.uk/?p=10980"
