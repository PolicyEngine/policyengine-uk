from policyengine_uk.model_api import *


class firm_sra_periodic_fee_paid(Variable):
    value_type = float
    entity = Firm
    label = "SRA firm periodic fee"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the periodic "
        "fee the firm paid the Solicitors Regulation Authority for the "
        "practising year, set by its gross fee turnover from offices in "
        "England and Wales: the band minimum plus the band rate on turnover "
        "above the band start (2026-27: £100 plus 0.92% up to £19,999, "
        "rising to £377,991 plus 0.08% from £150m). The formula has a "
        "minimum and a rate in each band, which a fee table row cannot "
        "hold. The £200 per overseas branch is its own row. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.sra.org.uk/mysra/fees/current-fees/"
