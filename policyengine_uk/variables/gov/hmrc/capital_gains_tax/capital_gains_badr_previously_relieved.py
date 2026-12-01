from policyengine_uk.model_api import *


class capital_gains_badr_previously_relieved(Variable):
    label = "Earlier gains counted against the Business Asset Disposal Relief limit"
    documentation = (
        "Total gains that count towards the Business Asset Disposal Relief "
        "lifetime limit from earlier relevant qualifying disposals, including "
        "relevant trust disposals and earlier Entrepreneurs' Relief. Enter the "
        "amount of gains that used the limit. The default is zero."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1992/12/section/169N/2026-04-06"
