from policyengine_uk.model_api import *


class qualifying_hospitality_spending(Variable):
    label = "Annual qualifying meals and accommodation excluding VAT"
    documentation = (
        "Enter restaurants_and_hotels_consumption without VAT too. It caps "
        "this amount. In 2020-21 and 2021-22 "
        "include taxable eat-in food and drink, hot takeaways and holiday "
        "accommodation, excluding alcohol. In 2026-27 include only taxable "
        "eat-in meals sold exclusively as children's meals. Include spending "
        "of these kinds throughout the year, before VAT."
    )
    entity = Household
    value_type = float
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    reference = [
        "https://www.legislation.gov.uk/uksi/2020/728/made",
        "https://www.legislation.gov.uk/uksi/2026/576/made",
    ]
