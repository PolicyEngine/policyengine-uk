from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import investment_gift_relief


class adjusted_net_income(Variable):
    value_type = float
    entity = Person
    label = "Adjusted net income"
    documentation = (
        "Income after relief for qualifying gifts of investments or property "
        "to charity (ITA 2007 s.431), gross Gift Aid and relieved pension "
        "contributions. The model deducts investment gifts and pension relief "
        "through allowances when calculating income charged to tax."
    )
    definition_period = YEAR
    reference = dict(
        title="Income Tax Act 2007, s. 58",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/58",
    )
    unit = GBP

    def formula(person, period, parameters):
        # ITA 2007 ss.23, 25 and 431 limit the gift to income left after
        # employee relief, before s.58 deducts Gift Aid and relief at source.
        income = person("net_income", period)
        income = income - investment_gift_relief(person, period, parameters, income)
        return (
            income
            - person("gift_aid_grossed_up", period)
            - person("pension_contributions_relief", period)
        )
