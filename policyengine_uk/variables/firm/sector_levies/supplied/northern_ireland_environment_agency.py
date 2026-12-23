from policyengine_uk.model_api import *


class firm_niea_water_charges_paid(Variable):
    value_type = float
    entity = Firm
    label = "Other NIEA water abstraction and discharge charges"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Northern "
        "Ireland Environment Agency water charges other than the "
        "application fee rows: the yearly abstraction and impoundment "
        "charges (volume, source, seasonality and consumptiveness factors "
        "times £494, minimum £48) and the yearly charges for monitored "
        "discharge consents (volume and contents factors times £687), until "
        "computed rows exist; and transfer, modification, variation, "
        "surrender and revocation fees, further licences, several effluents "
        "and the self-monitoring reduction. A term of firm_statutory_fees "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.daera-ni.gov.uk/sites/default/files/2026-09/Water%20Regulation%20-%20AIL%20Fees%20and%20Charges%20Schemes%20-%20WEF%201%20April%202026.PDF"
