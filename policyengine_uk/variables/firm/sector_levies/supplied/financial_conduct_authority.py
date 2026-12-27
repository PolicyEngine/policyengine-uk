from policyengine_uk.model_api import *


class firm_fca_e2_variable_fee_paid(Variable):
    value_type = float
    entity = Firm
    label = "FCA primary market fee, E.2 variable fee"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the E.2 "
        "variable primary market fee the firm paid the FCA for the fee "
        "year, set by its market capitalisation at the last business day of "
        "September before the fee year, by marginal bands per £m (2026/27: "
        "£0 up to £100m, £63.464169 per £m from £100m to £250m, £24.486348 "
        "to £1bn, £15.072350 to £5bn, £0.367659 to £25bn and £0.118782 "
        "above). Marginal bands cannot be held in one fee table row. A term "
        "of firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://handbook.fca.org.uk/handbook/fees4/fees4s25"
