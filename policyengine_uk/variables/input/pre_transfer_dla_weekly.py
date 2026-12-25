from policyengine_uk.model_api import *


class pre_transfer_dla_weekly(Variable):
    value_type = float
    entity = Person
    label = "Weekly DLA award before transfer to PIP"
    documentation = (
        "Combined weekly care and mobility award in pounds immediately before "
        "transfer. Enter only for a qualifying Northern Ireland reassessment."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/nisr/2016/250/regulation/2"
