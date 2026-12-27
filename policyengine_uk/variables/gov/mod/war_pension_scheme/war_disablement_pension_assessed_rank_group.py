from policyengine_uk.model_api import *


class war_disablement_pension_assessed_rank_group(Variable):
    value_type = float
    entity = Person
    label = "Assessed War Disablement Pension statutory rank group"
    documentation = "The statutory rank group already determined under article 3 and Schedule 1 Part I of the Service Pensions Order. Supply an exact integer from 1 to 15, or -1 when unknown. Fractional values remain available for validation instead of being truncated to an integer."
    definition_period = YEAR
    quantity_type = STOCK
    is_period_size_independent = True
    default_value = -1.0
    reference = "https://www.legislation.gov.uk/uksi/2006/606/schedule/1/part/I"
