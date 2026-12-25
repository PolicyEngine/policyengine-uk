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
        "Leave out the waiting days. The weeks are paid only in the year they "
        "are entered for."
    )
    definition_period = YEAR
    unit = "week"
    default_value = 0
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/2007/5/section/1A"
