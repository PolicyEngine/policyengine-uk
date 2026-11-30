from policyengine_uk.model_api import *


class taxable_social_security_income(Variable):
    value_type = float
    entity = Person
    label = "Modelled taxable benefits and State Pension"
    documentation = (
        "Uses social_security_income, the modelled sum of the State Pension and "
        "selected benefits, including Widowed Parent’s Allowance."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 577",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/577",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 578",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/578",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 645",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/645",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 658",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/658",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 660",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/660",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 661",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/661",
        ),
    ]
    unit = GBP

    adds = ["social_security_income"]
