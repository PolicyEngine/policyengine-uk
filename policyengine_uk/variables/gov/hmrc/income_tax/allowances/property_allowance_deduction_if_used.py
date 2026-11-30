from policyengine_uk.model_api import *


class property_allowance_deduction_if_used(Variable):
    value_type = float
    entity = Person
    label = "Deduction the property allowance gives if used"
    documentation = (
        "Measures the extra deduction from property profit after ordinary expenses "
        "and deductible finance costs. Full relief removes the positive profit. With "
        "known receipts above the allowance, the formula uses the excess of the "
        "allowance over expenses, capped at profit and floored at zero. If receipts "
        "are zero or below reported profit, it compares reported profit before "
        "residential finance costs with the allowance. Above the limit it assumes the "
        "reported profit already reflects the better treatment."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 783BD",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/783BD",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 783BE",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/783BE",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 783BF",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/783BF",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 783BH",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/783BH",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        allowance = parameters(period).gov.hmrc.income_tax.allowances.property_allowance
        receipts = person("property_rental_income", period)
        deductible_finance_costs = person("deductible_property_finance_costs", period)
        # Profit as computed with actual expenses, which include any finance
        # costs still deductible (before 2020-21). The allowance replaces all
        # of them.
        profit = person("property_income", period) - deductible_finance_costs
        expenses = person("property_allowable_expenses", period) + (
            deductible_finance_costs
        )
        # Receipts below profit (including the default zero) mean unknown.
        receipts_known = (receipts > 0) & (
            receipts >= person("property_income", period)
        )
        # Full relief (receipts within the allowance, s. 783BF) makes the
        # profit nil. Partial relief (s. 783BH) replaces actual expenses with
        # the allowance, which comes to the allowance's excess over them,
        # capped at profit; without receipts the expenses are unknown, and a
        # profit above the allowance is taken to reflect the better of the
        # two already.
        partial_relief = where(receipts_known, min_(profit, allowance - expenses), 0)
        relief = where(
            person("property_receipts_within_allowance", period),
            profit,
            partial_relief,
        )
        return max_(relief, 0)
