from policyengine_uk.model_api import *

from policyengine_uk.utils.income_tax_allocation import earned_income_exclusions


class earned_taxable_income(Variable):
    value_type = float
    entity = Person
    label = "Non-savings, non-dividend income for Income Tax"
    definition_period = YEAR
    reference = dict(
        title="Income Tax Act 2007, s. 10",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/10",
    )
    unit = GBP

    def formula(person, period, parameters):
        income_tax = parameters(period).gov.hmrc.income_tax
        exclusion_list = earned_income_exclusions(income_tax)
        # net_income deducts all trade loss relief against general income.
        # Add back the part set against savings and dividends, which the
        # exclusions take off at their full amounts (ITA 2007 s. 25).
        income = person("net_income", period) + person(
            "trade_loss_relief_against_savings_and_dividends", period
        )
        exclusions = add(person, period, exclusion_list)
        earned = max_(0, income - exclusions)
        if "received_allowances_earned_income" in exclusion_list:
            # Earned income is part of the non-savings income left after
            # the allowances, which the allocation computes without the
            # float32 rounding of the sum above.
            return min_(earned, person("non_savings_income_after_allowances", period))
        return earned
