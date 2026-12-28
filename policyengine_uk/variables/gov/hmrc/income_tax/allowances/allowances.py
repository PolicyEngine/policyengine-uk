from policyengine_uk.model_api import *


class allowances(Variable):
    value_type = float
    entity = Person
    label = "Allowances and reliefs deducted from the income tax base"
    documentation = (
        "If you override this amount for anyone, enter it for everyone for that year. "
        "Omitted entries count as zero."
    )
    definition_period = YEAR
    unit = GBP

    # ITA 2007 s.414(2): Gift Aid extends rate limits rather than deducting
    # the gift from the income charged to tax.
    adds = [
        "personal_allowance",
        "blind_persons_allowance",
        "blind_persons_allowance_from_claim",
        "covenanted_payments",
        "charitable_investment_gifts",
        "other_deductions",
        "pension_contributions_relief",
    ]
