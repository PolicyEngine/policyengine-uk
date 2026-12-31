from policyengine_uk.model_api import *


class additional_minimum_guarantee(Variable):
    label = "Additional Minimum Guarantee"
    documentation = (
        "Includes disability, carer, child and housing additions. Excludes "
        "transitional amounts for former income-related benefit recipients "
        "and protection on closure of Child Tax Credit (regulation 6(6)(b) and (e))."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/regulation/6"

    adds = "gov.dwp.pension_credit.guarantee_credit.additions"
