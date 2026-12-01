from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import IncomeTaxPrecision, round_income_tax_amount


class net_income_before_trade_loss_relief(IncomeTaxPrecision):
    value_type = float
    entity = Person
    label = "Net income before trade loss relief against general income"
    documentation = (
        "The components of income left after the Step 2 reliefs the model "
        "deducts inside them (ITA 2007 s.23), before trade loss relief against "
        "general income: the income that relief can be deducted from "
        "(s.25(4)). Includes basic income where a reform makes it taxable."
    )
    definition_period = YEAR
    unit = GBP
    reference = dict(
        title="Income Tax Act 2007 s. 23",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/23",
    )

    def formula(person, period, parameters):
        income_tax = parameters(period).gov.hmrc.income_tax
        basic_income = parameters(period).gov.contrib.ubi_center.basic_income
        income = np.zeros(person.count, dtype=np.float64)
        for component in income_tax.adjusted_net_income_components:
            income += add(person, period, [component])
        if basic_income.interactions.include_in_taxable_income:
            income += person("basic_income", period)
        return round_income_tax_amount(income)
