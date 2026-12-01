from policyengine_uk.model_api import *


class uc_assessment_periods_in_award(Variable):
    value_type = int
    entity = BenUnit
    label = "Universal Credit assessment periods in the award"
    documentation = (
        "Total number of consecutive monthly assessment periods in the "
        "modelled award, including periods without student income. The annual "
        "model assumes 12 periods and spreads other income uniformly over the "
        "year. Supply a shorter count for an award that covers part of the year."
    )
    definition_period = YEAR
    default_value = MONTHS_IN_YEAR
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/21"
