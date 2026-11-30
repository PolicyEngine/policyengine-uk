from policyengine_uk.model_api import *


class targeted_childcare_asylum_support(Variable):
    value_type = bool
    entity = BenUnit
    label = "Parent entitled to asylum support for targeted childcare"
    documentation = (
        "Whether a parent in this benefit unit is entitled to support under "
        "Part VI of the Immigration and Asylum Act 1999."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2014/2147/regulation/1"
