from policyengine_uk.model_api import *
from policyengine_uk.utils.property_businesses import separate_profits
from policyengine_uk.utils.single_precision import exact_amount, exact_difference


class taxable_property_income(Variable):
    value_type = float
    entity = Person
    label = "Amount of property income that is taxable"
    documentation = (
        "Property profits for income tax: property_income and rent-a-room "
        "receipts above the rent-a-room limit, less any finance costs still "
        "deductible (before 2020-21) and the property allowance deduction, "
        "floored at nil. The receipts above the limit are brought into account "
        "in the profits of the same UK property business (s. 797), so a loss "
        "on other lettings in the year comes off them. They are not relievable "
        "receipts for the property allowance. The overseas part of "
        "property_income is a separate business. Neither loss reduces the "
        "other profit. Unused losses are not carried forward. Relief against "
        "general income (ITA s.120) is not modelled. The single finance-cost "
        "input is allocated in proportion to positive profits because it "
        "does not identify the business that borrowed. Enter gross receipts "
        "to model the allowance when positive profits exceed it, even if a "
        "loss brings the combined result below it. "
        "If you override this amount for anyone, enter it for everyone for that year. "
        "Omitted entries count as zero."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax Act 2007, s. 118",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/118",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 268",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/268",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 272A",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/272A",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 797",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/797",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 783BB(2)",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/783BB",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        deduction = person("property_allowance_deduction", period)
        uk_only = max_(
            0,
            exact_difference(
                person("property_income", period),
                -person("taxable_rent_a_room_income", period),
                person("deductible_property_finance_costs", period),
                deduction,
            ),
        )
        return where(
            person("overseas_property_income", period) != 0,
            max_(0, separate_profits(person, period) - exact_amount(deduction)),
            uk_only,
        )
