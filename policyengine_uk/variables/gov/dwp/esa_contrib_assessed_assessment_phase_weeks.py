from policyengine_uk.model_api import *


class esa_contrib_assessed_assessment_phase_weeks(Variable):
    value_type = int
    entity = Person
    label = (
        "Weeks of contributory Employment and Support Allowance in the assessment phase"
    )
    documentation = (
        "Whole weeks payable in the year in the assessment phase, usually the "
        "first 13. Leave out the waiting days, and weeks past the 365 days for "
        "which an award outside the support group can last (Welfare Reform Act "
        "2007 s. 1A), counting earlier years. The weeks are paid only in the "
        "year they are entered for."
    )
    definition_period = YEAR
    unit = "week"
    default_value = 0
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/2007/5/section/1A"
