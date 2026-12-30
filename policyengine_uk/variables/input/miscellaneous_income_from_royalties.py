from policyengine_uk.model_api import *


class miscellaneous_income_from_royalties(Variable):
    value_type = float
    entity = Person
    label = "miscellaneous income from royalties and similar taxed sources"
    documentation = (
        "The part of miscellaneous_income that is royalties, or other income "
        "charged to income tax under ITTOIA 2005 Part 5 Chapters 2 to 7, such "
        "as income from an estate in administration or an annual payment. It "
        "is part of miscellaneous_income, not added to it, and counts up to "
        "miscellaneous_income where that is positive. Universal Credit counts "
        "it as unearned income, not earnings "
        "(uc_unearned_miscellaneous_income). "
        "Council Tax Reduction follows that where it reads Universal Credit's "
        "figures. Every other rule reads miscellaneous_income as a whole. "
        "Leave it at zero when unknown. "
        "Leave out royalties that are profits of a trade, profession or "
        "vocation, such as an author's, which are self-employed earnings; "
        "income from a trust, which has its own input "
        "(miscellaneous_income_from_trusts); and income charged under Chapter "
        "8 (income_not_otherwise_charged), which can be pay for work and "
        "which the trading allowance relieves."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Universal Credit Regulations 2013 reg. 66(1)(m)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/66",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 579",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/579",
        ),
    ]
    uprating = "gov.economic_assumptions.indices.obr.per_capita.gdp"
