from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ahwp_follow_up_visits_beef_with_pi_hunt(Variable):
    value_type = int
    entity = Firm
    label = "Animal Health and Welfare Pathway endemic disease follow-up visits, beef with a PI hunt"
    documentation = (
        "Number of Animal Health and Welfare Pathway endemic disease follow-up vet visits "
        "for beef with a PI hunt that Defra paid the firm for in the year. Read by "
        "firm_animal_health_and_welfare_pathway_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/guidance/how-much-you-can-claim-to-improve-animal-health-and-welfare"
