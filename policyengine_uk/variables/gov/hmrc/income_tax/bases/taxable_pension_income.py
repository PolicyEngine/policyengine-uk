from policyengine_uk.model_api import *


class taxable_pension_income(Variable):
    value_type = float
    entity = Person
    label = "Taxable private pension income"
    documentation = (
        "Uses the supplied private and occupational pension income. The model counts "
        "the State Pension through taxable_social_security_income."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 567",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/567",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 571",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/571",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 578",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/578",
        ),
    ]
    unit = GBP

    adds = ["private_pension_income"]
