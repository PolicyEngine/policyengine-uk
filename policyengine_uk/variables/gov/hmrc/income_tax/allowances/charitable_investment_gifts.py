from policyengine_uk.model_api import *


class charitable_investment_gifts(Variable):
    value_type = float
    entity = Person
    label = "Deductible gifts of investments to charity"
    reference = [
        dict(
            title="Income Tax Act 2007 s. 431",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/431",
        ),
        dict(
            title="Income Tax Act 2007 s. 434",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/434",
        ),
    ]
    documentation = (
        "Supply the relievable amount for a qualifying gift of investments or land. "
        "The model includes this amount in the reliefs and allowances available for "
        "allocation against income."
    )
    definition_period = YEAR
    unit = GBP
