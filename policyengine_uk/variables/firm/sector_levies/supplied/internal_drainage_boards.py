from policyengine_uk.model_api import *


class firm_idb_drainage_rates_paid(Variable):
    value_type = float
    entity = Firm
    label = "Internal drainage board drainage rates"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the drainage "
        "rates the firm paid internal drainage boards in England as "
        "occupier of agricultural land and buildings: pence in the pound of "
        "annual value, set each year by each board (Land Drainage Act 1991 "
        "Part IV). Special levies paid by councils are not included. A term "
        "of firm_statutory_levies through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/consultations/land-drainage-draft-statutory-instrument/outcome/summary-of-responses-and-government-response"
