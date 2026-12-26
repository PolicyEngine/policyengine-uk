from policyengine_uk.model_api import *


class esa_contrib_assessed_weekly_pension(Variable):
    value_type = float
    entity = Person
    label = "Weekly pension for contributory Employment and Support Allowance"
    documentation = (
        "The person's own weekly pension payments and Pension Protection Fund "
        "payments that can reduce the award, before the £85 disregard. The "
        "same amount applies all year. Zero is assumed if omitted. "
        "Report the award if the pension changes."
    )
    definition_period = YEAR
    unit = f"{GBP}/week"
    default_value = 0
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/uksi/2013/379/regulation/67"
