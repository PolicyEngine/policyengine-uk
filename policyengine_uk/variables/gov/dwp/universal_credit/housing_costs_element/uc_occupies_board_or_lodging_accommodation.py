from policyengine_uk.model_api import *


class uc_occupies_board_or_lodging_accommodation(Variable):
    value_type = bool
    default_value = True
    entity = Person
    definition_period = YEAR
    label = (
        "Board or lodging accommodation meets the Universal Credit occupation condition"
    )
    documentation = (
        "Whether the accommodation for this payer’s board or lodging rent meets "
        "the Universal Credit occupation condition, including treated occupation. "
        "The model assumes that people who supply board or lodging rent occupy "
        "that accommodation as their home unless they supply false."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/3",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/26",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/3",
    )
