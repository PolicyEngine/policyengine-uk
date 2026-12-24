from policyengine_uk.model_api import *


class widowed_parents_allowance_assessed_partner_unmarried(Variable):
    value_type = bool
    entity = Person
    label = "Lived with the partner who died without being married or civil partners"
    documentation = (
        "The Bereavement Benefits (Remedial) Order 2023 opened the allowance "
        "to these survivors, with effect from 30 August 2018, so none of "
        "their weeks before that date are paid."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2023/134/article/1",
        "https://www.legislation.gov.uk/uksi/2023/134/article/5",
    )
