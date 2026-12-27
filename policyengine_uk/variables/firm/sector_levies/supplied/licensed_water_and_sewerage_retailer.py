from policyengine_uk.model_api import *


class firm_scottish_trade_effluent_charges_paid(Variable):
    value_type = float
    entity = Firm
    label = "Scottish trade effluent charges"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the trade "
        "effluent charges the firm paid its licensed water and sewerage "
        "retailer in Scotland for discharging trade effluent to the public "
        "sewer (Sewerage (Scotland) Act 1968 Part II), based on volume, "
        "strength and availability. Scottish Water's wholesale rates were "
        "not confirmed. A term of firm_statutory_fees through the fee "
        "table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.scottishwater.co.uk/Business-and-Developers/Wholesale-Charges"
    )
