from policyengine_uk.model_api import *


class received_allowances(Variable):
    value_type = float
    entity = Person
    label = "Allowances and reliefs allocated to income"
    reference = dict(
        title="Income Tax Act 2007 s. 25",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/25",
    )
    documentation = (
        "Adds the deductions allocated to non-savings, savings and dividend income. "
        "The savings and dividend amounts can include trade loss relief against "
        "general income."
    )
    definition_period = YEAR
    unit = GBP

    adds = [
        "received_allowances_earned_income",
        "received_allowances_savings_income",
        "received_allowances_dividend_income",
    ]
