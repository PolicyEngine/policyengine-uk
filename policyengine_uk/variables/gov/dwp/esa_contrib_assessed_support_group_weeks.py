from policyengine_uk.model_api import *


class esa_contrib_assessed_support_group_weeks(Variable):
    value_type = int
    entity = Person
    label = (
        "Weeks of contributory Employment and Support Allowance in the support group"
    )
    documentation = (
        "Whole weeks payable in the year, after the assessment phase, in "
        "which the person has limited capability for work-related activity. "
        "Leave out waiting days. Enter weeks for this year only. "
        "Count the 365 days across years, excluding support group days, "
        "other days entitled to the support component and assessment days "
        "immediately followed by either. A new period can start if both "
        "contribution conditions are met again and the second uses a pair "
        "including a year later than the previous pair's last year "
        "(Welfare Reform Act 2007 s. 1A(3) and (5))."
    )
    definition_period = YEAR
    unit = "week"
    default_value = 0
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/2007/5/section/1A"
