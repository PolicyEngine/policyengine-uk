from policyengine_uk.model_api import *


class total_pension_income(Variable):
    label = "Total pension income"
    reference = [
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 571",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/571",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 578",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/578",
        ),
    ]
    documentation = "Adds private and occupational pension income to the State Pension."
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    adds = ["private_pension_income", "state_pension"]
