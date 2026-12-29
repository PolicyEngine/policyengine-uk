from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import calc_main_income_tax


class earned_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Income tax on earned income"
    documentation = (
        "If you override this amount for anyone, enter it for everyone for that year. "
        "An omitted entry or an explicit zero gives no low earner’s pension "
        "payment when any income is left after the contributions."
    )
    definition_period = YEAR
    reference = dict(
        title="Income Tax Act 2007, s. 10",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/10",
    )
    unit = GBP

    def formula(person, period, parameters):
        rates = parameters(period).gov.hmrc.income_tax.rates
        income = person("earned_taxable_income", period)
        gross_gift = person("gift_aid_grossed_up", period)
        return calc_main_income_tax(person, period, rates, income, gross_gift)
