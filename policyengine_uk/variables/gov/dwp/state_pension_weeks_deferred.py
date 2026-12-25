from policyengine_uk.model_api import *


class state_pension_weeks_deferred(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    default_value = 0
    label = "Qualifying weeks of State Pension deferral"
    documentation = (
        "Whole qualifying weeks for a higher regular pension at claim. "
        "Exclude non-counting days such as days on Pension Credit, Universal "
        "Credit or Carer's Allowance. With positive weeks enter the State "
        "Pension without the increase in state_pension_reported. Leave at "
        "zero for survey receipts or totals already including the increase. "
        "A direct state_pension input overrides the calculated total."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2015/173/regulation/11",
        "https://www.legislation.gov.uk/uksi/2015/173/regulation/12",
        "https://www.legislation.gov.uk/uksi/1979/642/regulation/4",
    )
