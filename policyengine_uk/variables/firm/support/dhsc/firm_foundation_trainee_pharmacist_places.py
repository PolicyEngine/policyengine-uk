from policyengine_uk.model_api import *


class firm_foundation_trainee_pharmacist_places(Variable):
    value_type = float
    entity = Firm
    label = "Foundation trainee pharmacist places filled (England)"
    documentation = (
        "Full-time equivalent foundation trainee pharmacist training places "
        "the firm filled in the year in its community pharmacies in England, "
        "each for a year. A place filled for part of the year counts as the "
        "share of the year. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "place"
    reference = "https://faq.nhsbsa.nhs.uk/knowledgebase/article/KA-03206/en-us"
