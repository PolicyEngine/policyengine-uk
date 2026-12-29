from policyengine_uk.model_api import *


class other_fermented_sparkling_share(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    label = "Share of other fermented drinks that is sparkling"
    documentation = (
        "Only alcohol duty before 1 August 2023 depends on it: sparkling other fermented drinks "
        "above 5.5% and up to 15% had rates of their own."
    )
    unit = "/1"
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1979/4/schedule/1"
