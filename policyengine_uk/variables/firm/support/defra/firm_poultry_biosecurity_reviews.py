from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_poultry_biosecurity_reviews(Variable):
    value_type = int
    entity = Firm
    label = "Poultry biosecurity reviews paid for in the year"
    documentation = (
        "Number of Poultry Biosecurity Review vet reviews, across all the "
        "firm's sites, that Defra paid the firm for in the year. Read by "
        "firm_poultry_biosecurity_review_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/guidance/poultry-biosecurity-review-funding-guidance-for-poultry-keepers-and-vets"
