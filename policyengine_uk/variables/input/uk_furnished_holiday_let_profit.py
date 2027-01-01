from policyengine_uk.model_api import *


class uk_furnished_holiday_let_profit(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    default_value = 0
    label = "Taxable profit from qualifying UK furnished holiday lettings"
    documentation = (
        "The part of this year's taxable property profit already included in "
        "property_income that comes from qualifying UK furnished holiday lets. "
        "Enter the profit after deductions, and after its share of the "
        "property allowance and of any finance costs. Through 2024-25 it counts towards "
        "student loan repayments on a tax return even when other unearned "
        "income is £2,000 or less."
    )
    reference = [
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/29",
        "https://www.legislation.gov.uk/nisr/2009/128/regulation/24",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/127/2024-04-06",
        "https://www.legislation.gov.uk/ukpga/2025/8/schedule/5",
    ]
