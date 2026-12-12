from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import income_tax_base


class higher_rate_savings_income(Variable):
    value_type = float
    entity = Person
    label = "Savings income at the higher rate"
    definition_period = YEAR
    reference = dict(
        title="Income Tax Act 2007, s. 11D",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/11D",
    )
    unit = GBP

    def formula(person, period, parameters):
        thresholds = parameters(period).gov.hmrc.income_tax.rates.uk.thresholds
        # ITA 2007 s.414(2)(b): extend both UK rate limits by the gross gift.
        gross_gift = person("gift_aid_grossed_up", period)
        # Savings sit above all non-savings income, property income
        # included (ITA 2007 s. 16).
        other_income = person("non_savings_taxable_income", period)
        savings_after_allowances = max_(
            0,
            income_tax_base(person, "taxable_savings_interest_income", period)
            - person("received_allowances_savings_income", period),
        )
        zero_rate_savings = min_(
            savings_after_allowances,
            person("savings_starter_rate_income", period)
            + person("savings_allowance", period),
        )
        taxable_savings_start = other_income + zero_rate_savings
        higher_rate_amount_with = clip(
            other_income + savings_after_allowances,
            (thresholds[1] + gross_gift),
            (thresholds[2] + gross_gift),
        )
        higher_rate_amount_without = clip(
            taxable_savings_start,
            (thresholds[1] + gross_gift),
            (thresholds[2] + gross_gift),
        )
        return max_(0, higher_rate_amount_with - higher_rate_amount_without)
