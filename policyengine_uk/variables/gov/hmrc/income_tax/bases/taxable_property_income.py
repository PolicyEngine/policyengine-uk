from policyengine_uk.model_api import *


class taxable_property_income(Variable):
    value_type = float
    entity = Person
    label = "Amount of property income that is taxable"
    documentation = (
        "Deducts the deductible finance costs and the property allowance deduction "
        "from property_income, with a floor of zero. It then adds "
        "taxable_rent_a_room_income, which assumes the alternative basis election for "
        "qualifying receipts above the rent-a-room limit."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 268",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/268",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 272A",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/272A",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 783BB",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/783BB",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 797",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/797",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 800",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/800",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        return max_(
            0,
            person("property_income", period)
            - person("deductible_property_finance_costs", period)
            - person("property_allowance_deduction", period),
        ) + person("taxable_rent_a_room_income", period)
