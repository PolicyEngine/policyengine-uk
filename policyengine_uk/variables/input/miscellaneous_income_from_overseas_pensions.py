from policyengine_uk.model_api import *


class miscellaneous_income_from_overseas_pensions(Variable):
    value_type = float
    entity = Person
    label = "miscellaneous income from overseas pensions"
    documentation = (
        "The part of miscellaneous_income that is a pension paid from outside "
        "the UK: a foreign state pension, or a pension from an overseas "
        "scheme. It is part of miscellaneous_income, not added to it, and "
        "counts up to miscellaneous_income where that is positive. Universal "
        "Credit counts it as unearned income, not earnings "
        "(uc_unearned_miscellaneous_income). "
        "Council Tax Reduction follows that where it reads Universal Credit's "
        "figures. Every other rule reads miscellaneous_income as a whole. "
        "Leave it at zero when unknown. "
        "Leave out a pension already in private_pension_income."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Universal Credit Regulations 2013 reg. 66(1)(a), (da) and (2)(a)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/66",
        ),
        dict(
            title="State Pension Credit Act 2002 s. 16(1)(g)",
            href="https://www.legislation.gov.uk/ukpga/2002/16/section/16",
        ),
    ]
    uprating = "gov.economic_assumptions.indices.obr.per_capita.gdp"
