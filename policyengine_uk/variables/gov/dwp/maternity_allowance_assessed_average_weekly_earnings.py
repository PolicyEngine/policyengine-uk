from policyengine_uk.model_api import *


class maternity_allowance_assessed_average_weekly_earnings(Variable):
    value_type = float
    entity = Person
    label = "Average weekly earnings for Maternity Allowance"
    documentation = (
        "Gross earnings in the 13 best-paid of the 66 weeks before the week "
        "the baby is due, divided by 13. The weeks need not be in a row. A "
        "self-employed week counts as the sum whose 90% is the standard rate "
        "in force that week if she paid a Class 2 contribution for it, and as "
        "the £30 threshold if she could have paid one and did not. This is a "
        "weekly amount, and it is read only for AVERAGE_EARNINGS."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/35A",
        "https://www.legislation.gov.uk/uksi/2000/688",
    )
