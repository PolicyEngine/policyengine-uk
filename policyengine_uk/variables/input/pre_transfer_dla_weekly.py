from policyengine_uk.model_api import *


class pre_transfer_dla_weekly(Variable):
    value_type = float
    entity = Person
    label = "Weekly DLA award before transfer to PIP"
    documentation = (
        "Combined weekly care and mobility award in pounds immediately before "
        "termination (regulation 2). If the award differed at transition, "
        "first check that the transition-date DLA exceeded PIP by at least "
        "£10 (regulation 8). Otherwise enter zero qualifying weeks. Enter "
        "only for a qualifying Northern Ireland reassessment."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/nisr/2016/250/regulation/2",
        "https://www.legislation.gov.uk/nisr/2016/250/regulation/8",
    )
