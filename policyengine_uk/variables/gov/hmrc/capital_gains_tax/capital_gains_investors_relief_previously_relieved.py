from policyengine_uk.model_api import *


class capital_gains_investors_relief_previously_relieved(Variable):
    label = "Earlier gains counted against the Investors' Relief limit"
    documentation = (
        "Total gains charged at the Investors' Relief rate on earlier "
        "disposals, including reckonable gains from earlier trust disposals "
        "for which the person was an eligible beneficiary. Enter the amount "
        "of gains that used the limit. The default is zero."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1992/12/section/169VK/2026-04-06"
