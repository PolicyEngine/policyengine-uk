from policyengine_uk.model_api import *


class child_benefit_paid_in_week(Variable):
    value_type = float
    default_value = -1.0
    entity = Person
    label = "Child Benefit paid for the week beginning on this date"
    definition_period = DAY
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/1/section/681B",
        "https://www.legislation.gov.uk/ukpga/2003/1/section/681E",
        "https://www.legislation.gov.uk/ukpga/2003/1/section/681H",
    )
    documentation = (
        "Enter the paid amount for each benefit week on its Monday, after the "
        "exclusions in section 681E. Record it against the person entitled. "
        "Supply the complete tax year's payments for the benefit unit. Weekly "
        "records take precedence over its annual total for the charge. Use "
        "zero for a week with no payment and -1 for a missing record."
    )
