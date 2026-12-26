from policyengine_uk.model_api import *


class best_start_higher_birth_payment_exception(Variable):
    label = "Best Start Pregnancy and Baby Payment higher-rate exception applies"
    documentation = (
        "Whether the family qualifies for the higher Pregnancy and Baby "
        "Payment even though there are older children. This covers qualifying "
        "cases of domestic abuse, assumed responsibility and exceptions for "
        "certain displaced families. Enter a determination for the relevant "
        "birth or pregnancy."
    )
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ssi/2018/370/schedule/2/paragraph/6"
