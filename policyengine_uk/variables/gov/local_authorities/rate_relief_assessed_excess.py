from policyengine_uk.model_api import *


class rate_relief_assessed_excess(Variable):
    value_type = float
    entity = BenUnit
    label = "Monthly income above the UC maximum at the Rate Relief assessment"
    definition_period = YEAR
    unit = GBP
    default_value = -1
    documentation = (
        "Enter the monthly excess at the relevant date for the whole rating "
        "year if pay varies. Include UC and deduct half the work allowance "
        "from net earnings before comparing income with the UC maximum. "
        "Enter zero if there is no excess. Otherwise the annual calculation "
        "assumes steady pay. For part-year entitlement enter the actual "
        "annual relief in universal_credit_rate_relief."
    )
    reference = "https://www.legislation.gov.uk/nisr/2017/184/regulation/10"
