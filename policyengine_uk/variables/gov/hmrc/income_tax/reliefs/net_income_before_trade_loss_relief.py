from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    add_exact_with_statutory_marriage_allowance,
)
from policyengine_uk.utils.single_precision import exact_amount_if_unique


def income_before_trade_loss_relief(person, period, parameters):
    """The components of income added up to the penny, before it is stored."""
    p = parameters(period)
    # A person whose income is exactly a limit must not be a fraction of a
    # penny above it, so add the amounts the stored numbers stand for.
    income = add_exact_with_statutory_marriage_allowance(
        person,
        period,
        p.gov.hmrc.income_tax.adjusted_net_income_components,
        "adjusted_net_income_components",
    )
    if p.gov.contrib.ubi_center.basic_income.interactions.include_in_taxable_income:
        income = income + exact_amount_if_unique(person("basic_income", period))
    return income


class net_income_before_trade_loss_relief(Variable):
    value_type = float
    entity = Person
    label = "Net income before trade loss relief against general income"
    documentation = (
        "The components of income left after the Step 2 reliefs the model "
        "deducts inside them (ITA 2007 s.23), before trade loss relief against "
        "general income: the income that relief can be deducted from "
        "(s.25(4)). Includes basic income where a reform makes it taxable. "
        "If you override this amount for anyone, enter it for everyone for that year. "
        "An omitted entry or an explicit zero gives no low earner’s pension "
        "payment when any income is left after the contributions."
    )
    definition_period = YEAR
    unit = GBP
    reference = dict(
        title="Income Tax Act 2007 s. 23",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/23",
    )

    def formula(person, period, parameters):
        return income_before_trade_loss_relief(person, period, parameters)
