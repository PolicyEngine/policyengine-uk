from policyengine_uk.model_api import *


class miscellaneous_income_from_trusts(Variable):
    value_type = float
    entity = Person
    label = "miscellaneous income from trusts"
    documentation = (
        "The part of miscellaneous_income that is income from a trust. It is "
        "part of miscellaneous_income, not added to it, and counts up to "
        "miscellaneous_income where that is positive. Universal Credit counts "
        "it as unearned income, not earnings "
        "(uc_unearned_miscellaneous_income). "
        "Council Tax Reduction follows that where it reads Universal Credit's "
        "figures. Every other rule reads miscellaneous_income as a whole. "
        "Leave it at zero when unknown. "
        "Income tax charges it as non-savings income, with no credit for tax "
        "the trust paid. So use it for payments from trustees who are not UK "
        "resident, and enter payments from UK discretionary and accumulation "
        "trusts in discretionary_trust_payments instead. "
        "Leave out income from a trust that holds personal injury "
        "compensation or a payment from a special compensation scheme, which "
        "Universal Credit disregards (regulations 75 and 76). The model has "
        "no input for that disregard. If such income is in "
        "miscellaneous_income, Universal Credit counts it as earnings. To "
        "disregard it, leave it out of miscellaneous_income too, which also "
        "takes it out of income tax and every other rule."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Universal Credit Regulations 2013 reg. 66(1)(j)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/66",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 75(4)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/75",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 76",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/76",
        ),
    ]
    uprating = "gov.economic_assumptions.indices.obr.per_capita.gdp"
