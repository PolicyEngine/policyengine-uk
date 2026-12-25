from policyengine_uk.model_api import *


class afip_already_adjusted(Variable):
    label = "AFIP already reduced for the overlapping PIP or DLA award"
    documentation = (
        "Set to true if the entered Armed Forces Independence Payment has "
        "already been reduced by the overlapping PIP or DLA for this period. "
        "The Article 24A amount alone does not establish an earlier adjustment."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/517/article/24C",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/17",
    )
