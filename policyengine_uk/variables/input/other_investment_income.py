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
        "Certificates: enter that in tax_free_savings_income. Interest that "
        "only tax credits leave out, such as interest on a Windrush "
        "Compensation Scheme payment in its first 52 weeks (SI 2002/2006 reg. "
        "10(2)(f)), has no entry of its own, so tax credits count it if it is "
        "entered here."
    )
    definition_period = YEAR
    unit = GBP
    uprating = "gov.economic_assumptions.indices.obr.per_capita.savings_income_then_gdp"
