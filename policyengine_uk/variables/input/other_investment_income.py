from policyengine_uk.model_api import *


class other_investment_income(Variable):
    value_type = float
    entity = Person
    label = "other investment income"
    documentation = (
        "Savings income other than interest on UK bank and building society "
        "accounts, before tax: interest on National Savings and Investments "
        "products, gilts, corporate bonds and other securities, and the other "
        "savings income that Income Tax Act 2007 s. 18(3) lists. Include the "
        "person's share of interest from a trust that gives them a right to its "
        "income as it arises (an interest in possession trust). Income tax "
        "charges all of it as savings income. Leave out payments from "
        "discretionary and accumulation trusts, which are not savings income "
        "(discretionary_trust_payments), dividends (dividend_income) and rent "
        "(property_income)."
    )
    definition_period = YEAR
    unit = GBP
    reference = dict(
        title="Income Tax Act 2007 s. 18",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/18",
    )
    uprating = "gov.economic_assumptions.indices.obr.per_capita.gdp"
