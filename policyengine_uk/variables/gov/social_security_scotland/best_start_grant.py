from policyengine_uk.model_api import *


class best_start_grant(Variable):
    label = "Best Start Grant"
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2018/370/contents"
    adds = [
        "best_start_pregnancy_and_baby_payment",
        "best_start_early_learning_payment",
        "best_start_school_age_payment",
    ]
