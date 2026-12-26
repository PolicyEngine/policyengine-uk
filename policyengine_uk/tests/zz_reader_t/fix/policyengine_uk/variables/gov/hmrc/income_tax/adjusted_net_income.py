from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    income_after_investment_gift,
    investment_gift_relief,
)
from policyengine_uk.utils.single_precision import exact_amount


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
        relief = investment_gift_relief(person, period, parameters, income)
        gift_aid = person("gift_aid_grossed_up", period)
        pension = person("pension_contributions_relief", period)
        after = income_after_investment_gift(
            person, period, parameters, income, relief
        )
        in_pence = after - exact_amount(gift_aid) - exact_amount(pension)
        whole = np.round(in_pence, 2)
        in_pence = where(np.abs(in_pence - whole) < 0.003, whole, in_pence)
        return where(relief > 0, in_pence, income - gift_aid - pension)
