from policyengine_uk.model_api import *


class other_deductions(Variable):
    value_type = float
    entity = Person
    label = "Other deductions from the Income Tax base"
    reference = [
        dict(
            title="Income Tax Act 2007 s. 23",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/23",
        ),
        dict(
            title="Income Tax Act 2007 s. 24",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/24",
        ),
    ]
    documentation = (
        "Supply other deductible amounts that reduce income. Enter reductions to the "
        "tax due in other_tax_credits."
    )
    definition_period = YEAR
    unit = GBP
