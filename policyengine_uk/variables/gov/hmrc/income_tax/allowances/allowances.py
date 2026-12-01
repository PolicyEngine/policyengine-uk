from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import IncomeTaxPrecision


class allowances(IncomeTaxPrecision):
    value_type = float
    entity = Person
    label = "Allowances and reliefs deducted from the income tax base"
    definition_period = YEAR
    unit = GBP

    # ITA 2007 s.414(2): Gift Aid extends rate limits rather than deducting
    # the gift from the income charged to tax.
    adds = [
        "personal_allowance",
        "blind_persons_allowance",
        "covenanted_payments",
        "charitable_investment_gifts",
        "other_deductions",
        "pension_contributions_relief",
    ]
