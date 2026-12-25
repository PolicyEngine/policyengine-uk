from policyengine_uk.model_api import *


class other_investment_income(Variable):
    value_type = float
    entity = Person
    label = "other investment income"
    documentation = (
        "Taxable investment income from sources other than dividends, property, "
        "and net interest on UK bank accounts; may include taxable National "
        "Savings interest products, securities interest, interest from trusts "
        "or settlements, etc. Income tax and tax credits treat all of it as "
        "taxable, so leave out exempt interest, such as from National Savings "
        "Certificates: enter that in tax_free_savings_income."
    )
    definition_period = YEAR
    unit = GBP
    uprating = "gov.economic_assumptions.indices.obr.per_capita.gdp"
