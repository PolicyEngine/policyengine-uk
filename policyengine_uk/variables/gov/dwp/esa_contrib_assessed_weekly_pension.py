from policyengine_uk.model_api import *


class esa_contrib_assessed_weekly_pension(Variable):
    value_type = float
    entity = Person
    label = "Weekly pension for contributory Employment and Support Allowance"
    documentation = (
        "The person's own weekly pension payments and Pension Protection Fund "
        "payments that can reduce the award, before the £85 disregard. "
        "Include permanent health insurance payments under an employer's "
        "scheme unless the employee paid more than half the premium. The "
        "same amount applies all year. Enter it for each year: an amount entered "
        "for an earlier year doesn't count. If omitted (-1), it is taken as zero, "
        "unless annual private pension income exceeds £85 × 52; then the reported "
        "award stands. "
        "Report the award if the pension changes."
    )
    definition_period = YEAR
    unit = f"{GBP}/week"
    default_value = -1
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/379/regulation/64",
        "https://www.legislation.gov.uk/uksi/2013/379/regulation/67",
    )
