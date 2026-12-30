from policyengine_uk.model_api import *


class meets_sanctuary_scheme_exemption(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    label = "Meets the sanctuary scheme exemption conditions"
    documentation = (
        "The domestic violence, home adaptation and official evidence "
        "conditions for exemption from the social sector size criteria are met."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/A13",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/36",
    )
